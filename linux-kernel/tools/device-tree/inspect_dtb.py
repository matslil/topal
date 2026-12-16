"""Show the hosted Topal Device Tree result for one local board fixture."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


KERNEL = Path(__file__).resolve().parents[2]
TOPAL = KERNEL.parent / "target/debug/topal"
SOURCE = KERNEL / "kernel/firmware/device-tree.t"
GRAPH = KERNEL / "kernel/firmware/provider-graph.t"
CACHE = KERNEL / ".cache/x86_64"
MAX_FIXTURE = 4096
REFERENCE_ERRORS = (
    "invalid-index", "invalid-handle", "missing-provider", "missing-count",
    "invalid-count", "truncated-arguments", "partial-cell", "empty-list",
)
CLOCK_ERRORS = (
    "mixed-identifiers", "missing-clock-cells", "invalid-clock-cells",
    "missing-frequency", "invalid-frequency", "invalid-accuracy",
    "invalid-output-name", "unsupported-property",
)


class ResultReader:
    """Read only the declared shape of solve's displayed value, never source."""

    def __init__(self, text):
        self.text = text
        self.pos = 0

    def take(self, literal):
        if self.text.startswith(literal, self.pos):
            self.pos += len(literal)
            return True
        return False

    def expect(self, literal):
        if not self.take(literal):
            raise ValueError(f"unexpected Topal result at character {self.pos}")

    def number(self):
        match = re.compile(r"-?[0-9]+").match(self.text, self.pos)
        if not match:
            raise ValueError(f"expected integer at character {self.pos}")
        self.pos = match.end()
        return int(match.group())

    def boolean(self):
        if self.take("true"):
            return True
        self.expect("false")
        return False

    def optional(self, read):
        if self.take("None"):
            return None
        self.expect("Some ")
        return read()

    def product(self, *fields):
        self.expect("(")
        values = []
        for field in fields:
            if values:
                self.expect(", ")
            values.append(field())
        self.expect(")")
        return tuple(values)

    def series(self, read):
        values = []
        while self.take("Entry ( "):
            values.append(read())
            self.expect(", ")
        self.expect("Empty")
        for _ in values:
            self.expect(" )")
        return values

    def octets(self):
        return bytes(self.series(self.number))

    def name(self):
        return self.octets().decode("ascii")

    def raw(self):
        return self.product(
            self.number,
            lambda: self.series(lambda: self.product(self.number, self.number)),
            lambda: self.series(lambda: self.product(self.number, self.number, self.name)),
            lambda: self.series(lambda: self.product(self.number, self.name, self.octets)),
        )

    def identifiers(self):
        ranked = self.series(lambda: self.product(self.number, self.name))
        if any(rank != i for i, (rank, _) in enumerate(ranked)):
            raise ValueError("unexpected compatibility rank")
        return [name for _, name in ranked]

    def registers(self):
        def address():
            return self.optional(self.number)

        return [
            {"local": hex(local), "length": hexadecimal(length), "root": hexadecimal(root)}
            for local, length, root in self.series(
                lambda: self.product(self.number, address, address)
            )
        ]

    def view(self):
        return self.product(
            self.number, lambda: self.optional(self.boolean),
            lambda: self.optional(self.identifiers), lambda: self.optional(self.registers),
        )

    def diagnostic(self, choices):
        for name in choices:
            if self.take(f'"{name}"'):
                return name
        raise ValueError("unexpected Topal diagnostic")

    def reference_issue(self):
        return self.product(self.number, lambda: self.diagnostic(REFERENCE_ERRORS))

    def references(self):
        def link():
            return self.product(self.number, self.number, lambda: self.series(self.number))

        def result():
            return self.product(lambda: self.optional(self.reference_issue), lambda: self.series(link))

        def consumer():
            return self.product(self.number, self.name, result)

        return self.product(
            lambda: self.optional(lambda: self.series(lambda: self.product(self.number, self.number))),
            lambda: self.series(consumer),
        )

    def fixed_clock(self):
        def rate():
            return self.product(
                self.number, lambda: self.optional(self.number), lambda: self.optional(self.name),
            )

        return self.product(
            self.number, lambda: self.optional(lambda: self.diagnostic(CLOCK_ERRORS)),
            lambda: self.optional(rate),
        )

    def clock_plan(self):
        return self.product(self.number, lambda: self.optional(lambda: self.series(self.number)))

    def read(self):
        value = self.optional(
            lambda: self.product(
                self.raw, lambda: self.series(self.view), self.references,
                lambda: self.series(self.fixed_clock), lambda: self.series(self.clock_plan),
            )
        )
        if self.pos != len(self.text):
            raise ValueError("trailing Topal output")
        return value


def hexadecimal(value):
    return None if value is None else hex(value)


def describe_references(by_id, index, bindings):
    """Keep offsets, phandles and provider paths distinct in the report."""
    providers = {}
    for handle, owner in index or []:
        if owner not in by_id or handle in providers or by_id[owner]["phandle"] is not None:
            raise ValueError("inconsistent provider index")
        providers[handle] = owner
        by_id[owner]["phandle"] = handle
    for owner, name, (error, rows) in bindings:
        if owner not in by_id or name not in by_id[owner]["properties_hex"]:
            raise ValueError("unknown reference property")
        links = by_id[owner]["references"]
        if name in links:
            raise ValueError("duplicate reference property")
        if error is not None:
            offset, reason = error
            length = len(by_id[owner]["properties_hex"][name]) // 2
            if rows or offset < 0 or offset % 4 or offset > length:
                raise ValueError("inconsistent reference diagnostic")
            if (index is None) != (reason == "invalid-index"):
                raise ValueError("inconsistent index diagnostic")
            links[name] = None
            by_id[owner]["reference_errors"][name] = {"byte_offset": offset, "reason": reason}
            continue
        if not rows:
            raise ValueError("empty resolved list")
        links[name] = []
        for handle, provider, arguments in rows:
            if providers.get(handle) != provider:
                raise ValueError("reference does not match the provider index")
            links[name].append({
                "phandle": handle, "provider": by_id[provider]["path"], "arguments": arguments,
            })


def describe_clocks(by_id, clocks):
    """Keep the binding outcome on its node, independent of status and consumers."""
    owners = (node for node in by_id.values() if "fixed-clock" in (node["compatible"] or []))
    for node, (owner, error, rate) in zip(owners, clocks, strict=True):
        if owner != node["id"] or (error is None) == (rate is None):
            raise ValueError("inconsistent fixed clock result")
        if (len(node["compatible"]) != 1) != (error == "mixed-identifiers"):
            raise ValueError("inconsistent fixed clock match")
        if error is not None:
            node["fixed_clock_error"] = error
            continue
        frequency, accuracy, name = rate
        if not 0 <= frequency < 2**64 or (accuracy is not None and not 0 <= accuracy < 2**32):
            raise ValueError("fixed clock value out of range")
        if name is not None and (not name or not name.isascii() or not name.isprintable()):
            raise ValueError("invalid fixed clock output name")
        node["fixed_clock"] = {
            "frequency_hz": str(frequency), "accuracy_ppb": accuracy, "output_name": name,
        }


def describe_clock_plans(by_id, plans):
    """Audit Topal's node offsets against the paths in this same report."""
    nodes = {node["path"]: node for node in by_id.values()}
    if len(nodes) != len(by_id):
        raise ValueError("duplicate node path")

    def active(node):
        while node["available"] is True:
            if node["path"] == "/":
                return True
            node = nodes[node["path"].rpartition("/")[0] or "/"]
        return False

    def expected(consumer):
        links = consumer["references"]["clocks"]
        if not links or not active(consumer):
            return None
        providers = []
        for link in links:
            target = nodes[link["provider"]]
            if link["arguments"] or "fixed_clock" not in target or not active(target):
                return None
            providers.append(target["id"])
        return providers

    owners = [node for node in by_id.values() if "clocks" in node["properties_hex"]]
    if len(owners) != len(plans):
        raise ValueError("clock plan count does not match the clocks properties")
    for node, (owner, selected) in zip(owners, plans, strict=True):
        if owner != node["id"]:
            raise ValueError(f"clock plan owner {owner} does not match {node['path']}")
        if "clocks" not in node["references"]:
            raise ValueError(f"missing clock references for {node['path']}")
        if selected != expected(node):
            raise ValueError(f"inconsistent fixed clock selection for {node['path']}")
        node["fixed_clock_requests"] = selected


def describe(value):
    (cpu, reservations, nodes, properties), views, (index, bindings), clocks, plans = value
    by_id = {}
    for (owner, parent, name), (node, available, compatible, registers) in zip(
        nodes, views, strict=True
    ):
        if node != owner or owner in by_id:
            raise ValueError("node and property views disagree")
        if parent == -1 and not by_id and not name:
            path = "/"
        elif parent in by_id and name and "/" not in name:
            path = by_id[parent]["path"].rstrip("/") + "/" + name
        else:
            raise ValueError("invalid node name or parent")
        by_id[owner] = {
            "id": owner, "path": path, "available": available, "compatible": compatible,
            "registers": registers, "properties_hex": {}, "phandle": None, "references": {},
            "reference_errors": {},
        }
    if not by_id:
        raise ValueError("missing root")
    for owner, name, data in properties:
        if owner not in by_id or name in by_id[owner]["properties_hex"]:
            raise ValueError("inconsistent property owner or key")
        by_id[owner]["properties_hex"][name] = data.hex()
    describe_references(by_id, index, bindings)
    describe_clocks(by_id, clocks)
    describe_clock_plans(by_id, plans)
    return {
        "boot_cpu_id": cpu,
        "phandle_index_valid": index is not None,
        "reservations": [{"start": hex(start), "length": hex(n)} for start, n in reservations],
        "nodes": list(by_id.values()),
    }


def evaluate(source, data):
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE, prefix="board-") as work:
        text = Path(work) / "input.txt"
        text.write_text(data, encoding="ascii")
        result = subprocess.run(
            [TOPAL, source, text], text=True, capture_output=True, timeout=60, check=False,
        )
    if result.returncode or result.stderr:
        raise ValueError(f"Topal exit {result.returncode} with diagnostic {result.stderr.strip()}")
    return ResultReader(result.stdout.strip())


def graph_flags(reader, edges):
    def row():
        return reader.product(reader.number, reader.number, reader.boolean, reader.boolean)

    rows = reader.optional(lambda: reader.series(row))
    if rows is None or reader.pos != len(reader.text) or len(rows) != len(edges):
        raise ValueError("incomplete or unexpected dependency graph result")
    flags = {}
    for edge, (source, target, member, leads) in zip(edges, rows, strict=True):
        if edge != (source, target) or (member and leads):
            raise ValueError("inconsistent dependency graph result")
        if flags.setdefault(edge, (member, leads)) != (member, leads):
            raise ValueError("inconsistent repeated dependency")
    return flags


def annotate_dependencies(report):
    """Keep structural observations at their original property and position."""
    providers = {
        node["phandle"]: node["id"] for node in report["nodes"] if node["phandle"] is not None
    }
    complete = report["phandle_index_valid"]
    edges = []
    references = []
    for node in report["nodes"]:
        recognized = {"clocks", "resets", "power-domains"} & node["properties_hex"].keys()
        if recognized != node["references"].keys():
            raise ValueError("incomplete reference coverage")
        for entries in node["references"].values():
            if entries is None:
                complete = False
                continue
            for entry in entries:
                edges.append((node["id"], providers[entry["phandle"]]))
                references.append(entry)
    data = "\n".join(f"{source} {target}" for source, target in edges)
    flags = graph_flags(evaluate(GRAPH, data), edges)
    for edge, entry in zip(edges, references, strict=True):
        entry["on_cycle"], entry["leads_to_cycle"] = flags[edge]
    report["dependency_graph"] = {
        "scope": "resolved-firmware-references",
        "resolved_links": len(edges),
        "all_recognized_references_resolved": complete,
    }


def inspect(path, *, dependencies=False):
    if not path.is_file():
        raise ValueError("expected a local DTB file")
    with path.open("rb") as stream:
        data = stream.read(MAX_FIXTURE + 1)
    if len(data) > MAX_FIXTURE:
        raise ValueError("fixture exceeds the hosted test limit")
    value = evaluate(SOURCE, "".join(f"{n:03d}" for n in data)).read()
    if value is None:
        return None
    report = {"dtb_sha256": hashlib.sha256(data).hexdigest(), **describe(value)}
    if dependencies:
        annotate_dependencies(report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("--dependencies", action="store_true",
                        help="report cycles among resolved firmware references")
    args = parser.parse_args()
    try:
        report = inspect(args.board, dependencies=args.dependencies)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"Board inspection failed. {error}", file=sys.stderr)
        return 2
    if report is None:
        print("Topal rejected the Device Tree blob.", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

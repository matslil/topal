"""Exercise hosted fixed clock services for one consumer on a saved board."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from inspect_dtb import KERNEL, evaluate, inspect


REGISTRY = KERNEL / "kernel/drivers/fixed-clock-registry.t"
POLICY = KERNEL / "kernel/firmware/provider-policy.t"
LEDGER = KERNEL / "kernel/drivers/acquisitions.t"
REPLIES = {
    "ready": (2,), "acquired": (3,), "released": (3,), "rate": (1, 2),
    "waiting": (0,), "retiring": (0,), "closed": (0,), "not-held": (0,),
    "draining": (1,), "drained": (0,), "board-stopped": (0,),
}


def record(action, *fields):
    return " ".join(map(str, (action, *fields)))


def replies(reader):
    def row():
        name, fields = reader.product(
            lambda: reader.diagnostic(REPLIES), lambda: reader.series(reader.number),
        )
        if len(fields) not in REPLIES[name] or any(value < 0 for value in fields):
            raise ValueError(f"invalid {name} reply")
        if name == "draining" and fields[0] == 0:
            raise ValueError("draining requires an outstanding ticket")
        return name, tuple(fields)

    rows = reader.series(row)
    if reader.pos != len(reader.text):
        raise ValueError("trailing registry output")
    return rows


class Registry:
    """The hosted interpreter consumes a whole input. Check every replayed prefix."""

    def __init__(self):
        self.commands = []
        self.rows = []

    def send(self, *commands):
        updated = self.commands + list(commands)
        results = replies(evaluate(REGISTRY, "\n".join(updated)))
        if len(results) != len(updated) or results[:len(self.rows)] != self.rows:
            raise ValueError("inconsistent registry replay")
        current = results[len(self.rows):]
        self.commands, self.rows = updated, results
        return current


def require(actual, expected):
    if actual != expected:
        raise ValueError(f"expected {expected!r}, received {actual!r}")


def selected_providers(report, path):
    nodes = {node["path"]: node for node in report["nodes"]}

    def active(name):
        current = name
        while True:
            if current not in nodes or nodes[current]["available"] is not True:
                raise ValueError(f"unknown or unavailable node {current}")
            if current == "/":
                return nodes[name]
            current = current.rpartition("/")[0] or "/"

    consumer = active(path)
    entries = consumer["references"].get("clocks")
    if not report["phandle_index_valid"] or not entries:
        raise ValueError("expected resolved clock references")
    providers = []
    for entry in entries:
        provider = active(entry["provider"])
        if (provider["phandle"] != entry["phandle"] or entry["arguments"]
                or "fixed_clock" not in provider):
            raise ValueError(f"expected a fixed clock at {provider['path']}")
        providers.append(provider)
    # Check every position before the first publication. Two requests for
    # one source remain distinct even though the registry publishes it once.
    if consumer.get("fixed_clock_requests") != [node["id"] for node in providers]:
        raise ValueError("missing or inconsistent fixed clock selection")
    return consumer["id"], providers


def description(provider):
    clock = provider["fixed_clock"]
    rate = (int(clock["frequency_hz"]),)
    if clock["accuracy_ppb"] is not None:
        rate += (clock["accuracy_ppb"],)
    return rate


def obligations(events, state):
    reader = evaluate(LEDGER, "\n".join(events))
    reader.expect("Advanced " + state)
    if state == "RolledBack":
        held = []
    else:
        reader.expect(" ")
        held = reader.series(lambda: reader.product(reader.number, reader.number, reader.number))
    if reader.pos != len(reader.text):
        raise ValueError("trailing acquisition ledger output")
    return held


def shutdown_status(count):
    return ("draining", (count,)) if count else ("drained", ())


def exercise(report, path, retire_before=None, *, shutdown_before_release=False):
    """Drive one explicit setup and teardown. Every clock entry is required."""
    consumer, providers = selected_providers(report, path)
    if retire_before is not None and not 1 <= retire_before <= len(providers):
        raise ValueError("retirement position must identify a clock request")
    registry = Registry()
    unique = {node["id"]: node for node in providers}
    startup = [record("publish", origin, *description(node)) for origin, node in unique.items()]
    registrations = registry.send(*startup)
    identities = {}
    for origin, (status, identity) in zip(unique, registrations, strict=True):
        require(status, "ready")
        identities[origin] = identity
    if len(set(identities.values())) != len(identities):
        raise ValueError("registry reused a service identity")

    observations = registry.send(*(record("observe", node["id"]) for node in providers))
    events = []
    decisions = []
    for node, observation in zip(providers, observations, strict=True):
        require(observation, ("ready", identities[node["id"]]))
        decision = evaluate(POLICY, f"required resolved {observation[0]}").text
        require(decision, "AcquisitionCandidate")
        decisions.append(decision)
        events.append(record("request", *observation[1]))
    events.append("begin")

    acquired = []
    retired = set()
    for position, (_, identity) in enumerate(observations, 1):
        if position == retire_before:
            require(registry.send(record("retire", *identity)), [("closed", ())])
            retired.add(identity)
        (status, receipt), = registry.send(record("acquire", *identity, consumer))
        if position == retire_before:
            expected = "retiring" if any(item[:2] == identity for item in acquired) else "waiting"
            require(status, expected)
            decision = evaluate(POLICY, f"required resolved {status}").text
            require(decision, "ProviderRetiring" if expected == "retiring" else "Defer")
            decisions.append(decision)
            break
        require(status, "acquired")
        require(receipt[:2], identity)
        acquired.append(receipt)
        events.append(record("acquired", *receipt))

    success = len(acquired) == len(providers)
    events.append("succeeded" if success else "failed")
    state = "Transferred" if success else "Releasing" if acquired else "RolledBack"
    held = obligations(events, state)
    require(held, acquired[::-1])
    order = held.copy()
    observe = [record("observe", origin) for origin in unique]
    stopped = [("board-stopped", ())] * len(unique)
    remaining = []
    if shutdown_before_release:
        require(registry.send("shutdown", *observe), [shutdown_status(len(held)), *stopped])
        remaining.append(len(held))

    rates = []
    if success:
        values = registry.send(*(record("rate", *receipt, consumer) for receipt in acquired))
        for node, value in zip(providers, values, strict=True):
            require(value, ("rate", description(node)))
            rates.append(str(value[1][0]))

    # The session owns cleanup after transfer. Failed setup retains the
    # ledger until it has accepted each acknowledgment in reverse order.
    while held:
        receipt = held[0]
        release = record("release", *receipt, consumer)
        if shutdown_before_release:
            acknowledgment, status = registry.send(release, "shutdown")
            require(status, shutdown_status(len(held) - 1))
            remaining.append(len(held) - 1)
        else:
            acknowledgment, = registry.send(release)
        require(acknowledgment, ("released", receipt))
        if not success:
            events.append(record("released", *acknowledgment[1]))
            state = "RolledBack" if len(held) == 1 else "Releasing"
            require(obligations(events, state), held[1:])
        held = held[1:]
    if shutdown_before_release:
        require(registry.send(*observe, "shutdown"), [*stopped, shutdown_status(0)])
    else:
        close = [record("retire", *identity) for identity in identities.values() if identity not in retired]
        if close:
            require(registry.send(*close), [("closed", ())] * len(close))
        require(registry.send(*observe, "shutdown"), [("waiting", ())] * len(unique) + [shutdown_status(0)])
    result = {
        "dtb_sha256": report["dtb_sha256"], "consumer": path,
        "decisions": decisions, "setup": state, "rates_hz": rates,
        "receipts": acquired, "released": order, "providers_drained": len(unique),
    }
    if shutdown_before_release:
        result["shutdown_remaining"] = remaining
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("consumer", help="absolute node path with required fixed clocks")
    parser.add_argument("--retire-before", type=int, help="retire the provider before request N (one-based)")
    parser.add_argument("--shutdown-before-release", action="store_true",
                        help="shut down the board after setup and count tickets after each release")
    args = parser.parse_args()
    try:
        report = inspect(args.board)
        if report is None:
            print("Topal rejected the Device Tree blob.", file=sys.stderr)
            return 1
        result = exercise(report, args.consumer, args.retire_before,
                          shutdown_before_release=args.shutdown_before_release)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"Clock session failed. {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""TK-DRIVER-GRAPH-001. Compare Topal with an independent graph traversal."""

import itertools
from pathlib import Path
import subprocess
import tempfile
import unittest

from inspect_dtb import CACHE, KERNEL, TOPAL
from test_device_tree import Some, display


GRAPH = KERNEL / "kernel/firmware/provider-graph.t"


def expected(links):
    """Walk outward from each node, starting with its direct neighbours."""
    outgoing = {}
    for consumer, supplier in links:
        outgoing.setdefault(consumer, set()).add(supplier)

    def visit(start):
        seen = set()
        todo = list(outgoing.get(start, ()))
        while todo:
            node = todo.pop()
            if node not in seen:
                seen.add(node)
                todo.extend(outgoing.get(node, ()))
        return seen

    cyclic = {node for node in outgoing if node in visit(node)}
    rows = []
    for consumer, supplier in links:
        targets = visit(supplier)
        member = consumer in targets
        rows.append((consumer, supplier, member, not member and bool(targets & cyclic)))
    return rows


class ProviderGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.mkdir(parents=True, exist_ok=True)
        work = tempfile.TemporaryDirectory(dir=CACHE, prefix="provider-graph-")
        cls.addClassCleanup(work.cleanup)
        cls.work = Path(work.name)

    def evaluate(self, data):
        path = self.work / "links.txt"
        path.write_text(data, encoding="ascii")
        result = subprocess.run(
            [TOPAL, GRAPH, path], capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout.strip()

    def check_links(self, links, rows):
        data = "\n".join(f"{source} {target}" for source, target in links)
        self.assertEqual(self.evaluate(data), display(Some(rows)))

    def test_all_three_node_graphs(self):
        edges = list(itertools.product((0, 7, 42), repeat=2))
        for mask in range(1 << len(edges)):
            links = [edge for i, edge in enumerate(edges) if mask & (1 << i)]
            with self.subTest(links=links):
                self.check_links(links, expected(links))

    def test_wait_changes(self):
        # A model of outstanding waits. Resolving one edge breaks this cycle.
        self.check_links([(1, 2), (2, 3), (3, 2), (2, 4)], [
            (1, 2, False, True), (2, 3, True, False),
            (3, 2, True, False), (2, 4, False, False),
        ])
        self.check_links([(1, 2), (2, 3), (2, 4)], [
            (1, 2, False, False), (2, 3, False, False), (2, 4, False, False),
        ])

    def test_order_multiplicity_and_disconnected_components(self):
        links = [(8, 3), (3, 1), (2, 7), (9, 9), (1, 2), (7, 1),
                 (2, 4), (8, 3), (7, 1), (6, 5), (10, 9)]
        for order in (links, links[::-1], links[1::2] + links[::2]):
            with self.subTest(links=order):
                self.check_links(order, expected(order))

    def test_invalid_input(self):
        for data in ("1", "1 2 3", "-1 2", "1 -2", "-1 1 2", "1 2 bad 3 4"):
            with self.subTest(data=data):
                self.assertEqual(self.evaluate(data), "None")


if __name__ == "__main__":
    unittest.main()

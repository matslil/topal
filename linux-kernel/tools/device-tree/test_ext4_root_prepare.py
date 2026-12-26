"""TK-EXT4-ROOT-PREPARE-001. Read-only decisions on invented metadata."""

import unittest

from test_ext4 import HeaderComparison
from test_ext4_integrity import sealed


CLEAN = {58: 1, 224: 8}
CHECK = "condition is filesystems ext4 root-condition\n"


class Ext4RootCondition(HeaderComparison):
    show_stages = True

    def conditions(self, samples):
        cases, fields = [], {}
        for label, changes, expected in samples:
            fields[label] = sealed(CLEAN | changes)
            cases.append((f"condition (current, Some (facts, 11, 1024, 1024, {label}))",
                          expected))
        self.compare_headers(cases, CHECK, fields=fields)

    def test_clean(self):
        self.conditions([
            ("internal", {}, "CleanSuperblock"),
            ("plain", {92: 0x38, 224: 0}, "CleanSuperblock"),
            ("tracked", {92: 0x103C, 96: 0x22C2, 100: 0x146B, 640: 256},
             "CleanSuperblock"),
            ("minimal", {92: 0, 96: 0x42, 100: 0x400, 224: 0}, "CleanSuperblock"),
        ])

    def test_recovery(self):
        self.conditions([
            ("dirty", {58: 0}, "UncleanVolume"),
            ("errors", {58: 3}, "UncleanVolume"),
            ("replay", {96: 0xC6}, "UncleanVolume"),
            ("chain", {232: 0x1000000}, "UncleanVolume"),
            ("pending", {92: 0x103C, 100: 0x1046B, 640: 11}, "UncleanVolume"),
        ])

    def test_untrusted(self):
        setup = CHECK + """
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
"""
        self.compare_headers([
            ("condition (current, missing)", "UnverifiedSuperblock"),
            ("condition (current, Some (facts, 12, 1024, 1024, good))", "UnverifiedSuperblock"),
            ("condition (current, Some (facts, 11, 1024, 1024, bad))", "UnverifiedSuperblock"),
            ("condition (current, Some (facts, 11, 1024, 1024, old))", "UnverifiedSuperblock"),
        ], setup, fields={"good": sealed(CLEAN), "bad": sealed(CLEAN) | {58: 3}, "old": CLEAN})

    def test_features(self):
        self.conditions([
            ("fast", {92: 0x43C}, "UnsupportedVolume"),
            ("device", {96: 0xCA}, "UnsupportedVolume"),
            ("unknown", {100: 0x8000046B}, "UnsupportedVolume"),
            ("untyped", {96: 0xC0}, "UnsupportedVolume"),
            ("indirect", {96: 0x82}, "UnsupportedVolume"),
        ])

    def test_journal(self):
        self.conditions([
            ("missing", {224: 0}, "InconsistentInternals"),
            ("undeclared", {92: 0x38}, "InconsistentInternals"),
            ("elsewhere", {228: 1}, "InconsistentInternals"),
            ("external", {220: 0x80000000}, "InconsistentInternals"),
        ])

    def test_special(self):
        self.conditions([
            ("missing", {92: 0x103C}, "InconsistentInternals"),
            ("reserved", {92: 0x103C, 640: 8}, "InconsistentInternals"),
            ("outside", {92: 0x103C, 640: 257}, "InconsistentInternals"),
            ("undeclared", {640: 11}, "InconsistentInternals"),
            ("quota", {576: 11}, "InconsistentInternals"),
        ])


if __name__ == "__main__":
    unittest.main()

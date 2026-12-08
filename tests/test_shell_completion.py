"""Unit tests for DistraShell readline tab-completion."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from distra.kernel import DistraKernel
from distra.ontology import NodeType
from distra.shell import DistraShell


class TestDistraShellCompletion(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.kernel = DistraKernel(self.root)
        self.world = self.kernel.bootstrap_world(
            ulke="turkiye",
            arazi="disk0",
            beylik="anadolu",
            egemen="hakan",
            saray="saray",
            kat="kat-1",
            oda="ana-oda",
        )
        self.shell = DistraShell(
            self.kernel,
            actor="hakan",
            start_path="/turkiye/disk0/anadolu/saray/kat-1/ana-oda",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_empty_text_lists_children_of_current_node(self) -> None:
        self.assertEqual(
            self.shell.complete_gir("", "gir ", 4, 4),
            ["ana-dolap", "main"],
        )
        self.assertEqual(
            self.shell.complete_bak("", "bak ", 4, 4),
            ["ana-dolap", "main"],
        )
        self.assertEqual(
            self.shell.complete_cd("", "cd ", 3, 3),
            ["ana-dolap", "main"],
        )
        self.assertEqual(
            self.shell.complete_ls("", "ls ", 3, 3),
            ["ana-dolap", "main"],
        )

    def test_complete_gir_child_name_prefix(self) -> None:
        self.assertEqual(
            self.shell.complete_gir("ma", "gir ma", 4, 6),
            ["main"],
        )
        self.assertEqual(
            self.shell.complete_gir("ana-", "gir ana-", 4, 8),
            ["ana-dolap"],
        )
        # Simulated readline split on '-' delimiter
        self.assertEqual(
            self.shell.complete_gir("do", "gir ana-do", 8, 10),
            ["dolap"],
        )
        self.assertEqual(
            self.shell.complete_gir("yok", "gir yok", 4, 7),
            [],
        )

    def test_complete_absolute_paths(self) -> None:
        # Root children
        self.assertEqual(
            self.shell.complete_gir("/", "gir /", 4, 5),
            ["/turkiye"],
        )
        self.assertEqual(
            self.shell.complete_gir("", "gir /", 5, 5),
            ["turkiye"],
        )
        # Nested absolute path (full token vs readline slash-delimited token)
        line = "gir /turkiye/di"
        self.assertEqual(
            self.shell.complete_gir("/turkiye/di", line, 4, len(line)),
            ["/turkiye/disk0"],
        )
        self.assertEqual(
            self.shell.complete_gir("di", line, 13, len(line)),
            ["disk0"],
        )
        # Deep absolute path with bak
        deep_line = "bak /turkiye/disk0/anadolu/saray/kat-1/ana-oda/m"
        self.assertEqual(
            self.shell.complete_bak("m", deep_line, len(deep_line) - 1, len(deep_line)),
            ["main"],
        )
        # Unknown intermediate segment
        self.assertEqual(
            self.shell.complete_gir("x", "gir /yok/x", 9, 10),
            [],
        )

    def test_complete_parent_and_current_dot_segments(self) -> None:
        kat = self.world["kat"]
        self.kernel.create_node(
            NodeType.ODA, "yan-oda", owner="hakan", parent_id=kat.id
        )

        # '..' without slash offers '../' when not at root
        self.assertEqual(
            self.shell.complete_gir("..", "gir ..", 4, 6),
            ["../"],
        )
        # '../' lists sibling rooms under parent kat-1
        self.assertEqual(
            self.shell.complete_gir("../", "gir ../", 4, 7),
            ["../ana-oda", "../yan-oda"],
        )
        self.assertEqual(
            self.shell.complete_gir("", "gir ../", 7, 7),
            ["ana-oda", "yan-oda"],
        )
        self.assertEqual(
            self.shell.complete_gir("ya", "gir ../ya", 7, 9),
            ["yan-oda"],
        )
        # Multiple '..' levels up to saray -> kat-1
        self.assertEqual(
            self.shell.complete_gir("ka", "gir ../../ka", 10, 12),
            ["kat-1"],
        )
        # '.' stays at current node
        self.assertEqual(
            self.shell.complete_gir("./ma", "gir ./ma", 4, 8),
            ["./main"],
        )
        self.assertEqual(
            self.shell.complete_gir("ma", "gir ./ma", 6, 8),
            ["main"],
        )
        # '..' at root (current_id=None) returns no matches
        self.shell.current_id = None
        self.assertEqual(self.shell.complete_gir("../", "gir ../", 4, 7), [])
        self.assertEqual(self.shell.complete_gir("..", "gir ..", 4, 6), [])

    def test_complete_type_prefix_and_ambiguous_names(self) -> None:
        oda = self.world["oda"]
        self.kernel.create_node(NodeType.MASA, "ortak", owner="hakan", parent_id=oda.id)
        self.kernel.create_node(NodeType.DOLAP, "ortak", owner="hakan", parent_id=oda.id)

        # Ambiguous children are disambiguated with type:name
        self.assertEqual(
            self.shell.complete_gir("", "gir ", 4, 4),
            ["ana-dolap", "dolap:ortak", "main", "masa:ortak"],
        )
        self.assertEqual(
            self.shell.complete_gir("ort", "gir ort", 4, 7),
            ["dolap:ortak", "masa:ortak"],
        )
        # Explicit type:name prefix in final segment
        self.assertEqual(
            self.shell.complete_gir("masa:o", "gir masa:o", 4, 10),
            ["masa:ortak"],
        )
        # Readline split at ':' delimiter
        self.assertEqual(
            self.shell.complete_gir("o", "gir masa:o", 9, 10),
            ["ortak"],
        )
        # Intermediate type:name segment resolution
        line = "gir /ulke:turkiye/arazi:di"
        self.assertEqual(
            self.shell.complete_gir("/ulke:turkiye/arazi:di", line, 4, len(line)),
            ["/ulke:turkiye/arazi:disk0"],
        )
        self.assertEqual(
            self.shell.complete_gir("di", line, 24, len(line)),
            ["disk0"],
        )

    def test_complete_evrak_oku_names_and_paths(self) -> None:
        self.shell.current_id = self.world["masa"].id

        # Empty text in main desk includes both evrak and klasor children
        self.assertEqual(
            self.shell.complete_evrak_oku("", "evrak_oku ", 10, 10),
            ["Sistem-Ayrintilari", "distRA-Nedir.txt"],
        )
        # Direct evrak prefix completion
        self.assertEqual(
            self.shell.complete_evrak_oku("dist", "evrak_oku dist", 10, 14),
            ["distRA-Nedir.txt"],
        )
        # Nested evrak inside klasor/dosya
        nested = "evrak_oku Sistem-Ayrintilari/Mimari-ve-Kurallar/12"
        self.assertEqual(
            self.shell.complete_evrak_oku(
                "Sistem-Ayrintilari/Mimari-ve-Kurallar/12",
                nested,
                10,
                len(nested),
            ),
            ["Sistem-Ayrintilari/Mimari-ve-Kurallar/12-Katman-Kurallari.txt"],
        )
        self.assertEqual(
            self.shell.complete_evrak_oku("12", nested, len(nested) - 2, len(nested)),
            ["12-Katman-Kurallari.txt"],
        )
        # Absolute path to an evrak from a different current node
        self.shell.current_id = self.world["ulke"].id
        abs_line = (
            "evrak_oku /turkiye/disk0/anadolu/saray/kat-1/ana-oda/main/dist"
        )
        self.assertEqual(
            self.shell.complete_evrak_oku(
                "dist", abs_line, len(abs_line) - 4, len(abs_line)
            ),
            ["distRA-Nedir.txt"],
        )


if __name__ == "__main__":
    unittest.main()

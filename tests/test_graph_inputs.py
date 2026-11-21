import tempfile
import unittest
from pathlib import Path

from genrl.graph.alignment_parser import load_gaf
from genrl.graph.gfa_parser import load_gfa
from genrl.graph.hic import load_contacts


class GraphInputsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)

    def file(self, name, content):
        path = self.directory / name
        path.write_text(content, encoding="ascii")
        return path

    def test_gfa_segments_links_and_immutability(self):
        original = "H\tVN:Z:1.0\nS\ta\tACGT\nS\tb\t*\tLN:i:8\nL\ta\t+\tb\t-\t2M\n"
        path = self.file("graph.gfa", original)
        graph = load_gfa(path)
        self.assertEqual(graph.segments["a"].length, 4)
        self.assertEqual(graph.segments["b"].length, 8)
        self.assertEqual(graph.links[0].target_orientation, "-")
        self.assertEqual(path.read_text(), original)
        with self.assertRaises(TypeError):
            graph.segments["x"] = graph.segments["a"]

    def test_gfa_invalid(self):
        invalid = (
            "S\ta\tAC\nS\ta\tAC\n", "S\ta\tAC\tLN:i:3\n",
            "S\ta\t*\tXX:i:1\n", "S\ta\tAC\nL\ta\t+\tx\t+\t0M\n",
            "S\ta\tAC\nL\ta\t?\ta\t+\t0M\n", "P\tp\ta+\t*\n",
            "S\ta\tAC\nL\ta\t+\ta\t+\tgarbage\n",
        )
        for content in invalid:
            with self.subTest(content=content), self.assertRaises(ValueError):
                load_gfa(self.file("bad.gfa", content))

    def test_gaf_valid_and_invalid(self):
        graph = load_gfa(self.file("graph.gfa", "S\ta\tACGT\nS\tb\tTTTT\nL\ta\t+\tb\t-\t0M\n"))
        row = "read1\t8\t0\t8\t+\t>a<b\t8\t0\t8\t8\t8\t60\n"
        alignment = load_gaf(self.file("reads.gaf", row), graph)[0]
        self.assertEqual(alignment.path, (("a", "+"), ("b", "-")))
        for bad in (row.replace(">a<b", ">a<x"), row.replace("\t0\t8\t+", "\t9\t8\t+"),
                    row.replace("60\n", "256\n"), row.replace(">a<b", ">a:0-2<b"),
                    row.replace("60\n", "60\tcg:Z:8M\n")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                load_gaf(self.file("bad.gaf", bad), graph)

    def test_hic_missing_zero_normalization_and_duplicates(self):
        contacts = load_contacts(self.file("hic.tsv", "node_a\tnode_b\tcontacts\na\tb\t0\na\tc\t20\n"), scale=10)
        self.assertEqual((contacts.support("b", "a").value, contacts.support("b", "a").has_hic), (0.0, 1.0))
        self.assertEqual((contacts.support("a", "missing").value, contacts.support("a", "missing").has_hic), (0.0, 0.0))
        self.assertEqual(contacts.support("c", "a").value, 1.0)
        for text in ("node_a\tnode_b\tcontacts\na\tb\tNaN\n",
                     "node_a\tnode_b\tcontacts\na\tb\t1\nb\ta\t2\n",
                     "node_a\tnode_b\tcontacts\na\tb\t-1\n", "wrong\theader\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                load_contacts(self.file("bad.tsv", text), scale=10)
        for scale in (0, -1, float("nan")):
            with self.subTest(scale=scale), self.assertRaises(ValueError):
                load_contacts(self.directory / "hic.tsv", scale=scale)


if __name__ == "__main__":
    unittest.main()

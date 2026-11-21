import tempfile
import unittest
from pathlib import Path

from genrl.reference.fasta import load_fasta
from genrl.reference.verifier import (
    Occurrence, OrientedSegment, Placement, SelectedPath, check_join, continuity_metrics,
)


class ReferenceInputsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "reference.fa"

    def test_fasta(self):
        self.path.write_text(">chr1 description\nacgt\nNN\n>chr2\nTT\n")
        reference = load_fasta(self.path)
        self.assertEqual(reference["chr1"], "ACGTNN")
        for text in ("", "ACGT\n", ">x\n>x\nAC\n", ">x\nAC\n>x\nTT\n", ">x\nAC-Z\n"):
            self.path.write_text(text)
            with self.subTest(text=text), self.assertRaises(ValueError):
                load_fasta(self.path)

    def test_join_coordinates_orientation_and_ambiguity(self):
        ref = {"chr1": "A" * 100, "chr2": "C" * 100}
        placements = {"a": [Placement("chr1", 10, 20, "+")],
                      "b": [Placement("chr1", 20, 30, "+")]}
        def verify(a, b, values=placements, gap=0, overlap=0):
            return check_join(a, b, placements=values, reference=ref, max_gap=gap, max_overlap=overlap).status
        a = OrientedSegment("a", "+")
        b = OrientedSegment("b", "+")
        self.assertEqual(verify(a, b), "compatible")
        self.assertEqual(verify(OrientedSegment("b", "-"), OrientedSegment("a", "-")), "compatible")
        self.assertEqual(verify(b, a), "incompatible")
        self.assertEqual(verify(a, OrientedSegment("b", "-")), "incompatible")
        self.assertEqual(verify(a, b, {"a": placements["a"]}), "indeterminada")
        self.assertEqual(verify(a, b, {**placements, "b": placements["b"] * 2}), "indeterminada")
        self.assertEqual(verify(a, b, {**placements, "b": [Placement("chr2", 20, 30, "+")]}), "incompatible")
        self.assertEqual(verify(a, b, {**placements, "b": [Placement("chr1", 18, 30, "+")]}, overlap=2), "compatible")
        self.assertEqual(verify(a, b, {**placements, "b": [Placement("chr1", 12, 19, "+")]}, overlap=10), "incompatible")
        self.assertEqual(verify(a, b, {**placements, "b": [Placement("chr1", 22, 30, "+")]}, gap=2), "compatible")
        self.assertEqual(verify(a, b, {**placements, "b": [Placement("chr1", 22, 30, "+")]}, gap=1), "incompatible")
        with self.assertRaises(ValueError):
            verify(a, b, {**placements, "b": [Placement("chr1", 90, 101, "+")]})

    def test_continuity_n50_and_missing_information(self):
        first = SelectedPath((Occurrence("a", 100), Occurrence("b", 50)), (10,))
        second = SelectedPath((Occurrence("c", 60),), ())
        result = continuity_metrics([first, second])
        self.assertEqual((result.status, result.path_lengths, result.n50), ("calculada", (140, 60), 140))
        shared = SelectedPath((Occurrence("a", 100),), ())
        self.assertEqual(continuity_metrics([first, shared]).status, "indeterminada")
        repeat = SelectedPath((Occurrence("a", 100), Occurrence("a", 100)), (0,))
        self.assertEqual(continuity_metrics([repeat]).status, "indeterminada")
        self.assertEqual(continuity_metrics([SelectedPath((Occurrence("x", None),), ())]).status, "indeterminada")
        self.assertEqual(continuity_metrics([SelectedPath((Occurrence("x", 5), Occurrence("y", 5)), (None,))]).status, "indeterminada")
        with self.assertRaises(ValueError):
            continuity_metrics([SelectedPath((Occurrence("x", 5), Occurrence("y", 5)), (6,))])


if __name__ == "__main__":
    unittest.main()

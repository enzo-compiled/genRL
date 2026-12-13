import tempfile
import unittest
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

from genrl.graph.alignment_parser import Alignment
from genrl.graph.gfa_parser import load_gfa
from genrl.graph.walk_validation import validate_walk
from genrl.reference.long_bridge_audit import audit_bridges, load_long_truth, summarize_policy
from genrl.reference.fasta import load_fasta

ROOT = Path(__file__).resolve().parents[1]


class LongBridgeAuditTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name) / "graph.gfa"
        path.write_text("S\tl\tACGT\nS\tc\tGATC\nS\tr\tTTAC\nS\tx\tGGGG\n"
                        "L\tl\t+\tc\t+\t0M\nL\tc\t+\tr\t+\t0M\n"
                        "L\tc\t+\tx\t+\t0M\n", encoding="ascii")
        self.graph = load_gfa(path)
        self.reads = {"q": "A" * 12}
        self.truth = {"q": (0, 12, "+")}
        self.genome = "ACGTGATCTTAC"
        self.alignment = Alignment("q", 12, 0, 12, "+", (("l", "+"), ("c", "+"), ("r", "+")),
                                   12, 0, 12, 12, 12, 60)

    def audit(self, alignment=None, truth=None, genome=None):
        return audit_bridges(self.graph, [alignment or self.alignment], self.reads,
                             truth or self.truth, genome or self.genome, flank=2)

    def test_bridge_consistent_and_reverse_zone_not_invented(self):
        zones = self.audit()
        self.assertEqual(zones["c+"][0]["estado"], "consistente_origen")
        self.assertEqual(zones["c+"][0]["ocurrencias_en_origen"], 1)

    def test_partial_and_single_edge_are_not_bridges(self):
        short = Alignment("q", 12, 0, 12, "+", self.alignment.path, 12, 3, 10, 7, 7, 60)
        self.assertEqual(self.audit(short)["c+"], [])
        single = Alignment("q", 12, 0, 8, "+", (("c", "+"), ("r", "+")), 8, 0, 8, 8, 8, 60)
        self.assertEqual(self.audit(single)["c+"], [])

    def test_wrong_strand_and_missing_exact_sequence(self):
        wrong = self.audit(truth={"q": (0, 12, "-")})
        self.assertEqual(wrong["c+"][0]["estado"], "fuera_origen_o_hebra")
        missing = self.audit(genome="A" * 12)
        self.assertEqual(missing["c+"][0]["estado"], "sin_coincidencia_exacta")

    def test_reverse_strand_alignment(self):
        alignment = Alignment("q", 12, 0, 12, "-", self.alignment.path, 12, 0, 12, 12, 12, 60)
        zones = self.audit(alignment, truth={"q": (0, 12, "-")})
        self.assertEqual(zones["c+"][0]["estado"], "consistente_origen")

    def test_ambiguous_two_occurrences_in_origin(self):
        genome = self.genome + self.genome
        zones = self.audit(truth={"q": (0, 24, "+")}, genome=genome)
        self.assertEqual(zones["c+"][0]["estado"], "ambiguo_origen")

    def test_duplicate_alignments_and_policy_zeros(self):
        with self.assertRaises(ValueError):
            audit_bridges(self.graph, [self.alignment, self.alignment],
                          self.reads, self.truth, self.genome, flank=2)
        result = summarize_policy({"a+": []}, [["a+"]], 20)
        self.assertEqual(result["media_zonas_consistentes_origen"], 0)
        with self.assertRaises(ValueError):
            summarize_policy({"a+": []}, [["a+", "a+"]], 20)
        with self.assertRaises(ValueError):
            summarize_policy({"a+": [], "b+": []}, [["a+"], ["a+", "b+"]], 20)

    def test_overlap_offsets_and_reverse_candidate(self):
        path = Path(self.tmp.name) / "overlap.gfa"
        path.write_text("S\tl\tACGTA\nS\tc\tTACCC\nS\tr\tCCGGG\nS\tx\tCCAAA\nS\ty\tGGTTA\n"
                        "L\tl\t+\tc\t+\t2M\nL\tc\t+\tr\t+\t2M\n"
                        "L\tc\t+\tx\t+\t2M\nL\ty\t+\tc\t+\t2M\n", encoding="ascii")
        graph = load_gfa(path)
        alignment = Alignment("q", 11, 0, 11, "+", (("l", "+"), ("c", "+"), ("r", "+")),
                              11, 0, 11, 11, 11, 60)
        zones = audit_bridges(graph, [alignment], {"q": "ACGTACCCGGG"},
                              {"q": (0, 11, "+")}, "ACGTACCCGGG", flank=2)
        self.assertEqual(zones["c+"][0]["estado"], "consistente_origen")
        self.assertEqual(zones["c-"][0]["estado"], "consistente_origen")

    def test_walk_validation_rejects_missing_ambiguous_and_invalid_edges(self):
        root = Path(self.tmp.name)
        path = root / "invalid.gfa"
        alignment = Alignment("q", 8, 0, 8, "+", (("a", "+"), ("b", "+")),
                              8, 0, 8, 8, 8, 60)
        for links in ("", "L\ta\t+\tb\t+\t0M\nL\ta\t+\tb\t+\t0M\n",
                      "L\ta\t+\tb\t+\t5M\n", "L\ta\t+\tb\t+\t*\n"):
            path.write_text("S\ta\tACGT\nS\tb\tTTTT\n" + links, encoding="ascii")
            with self.subTest(links=links), self.assertRaises(ValueError):
                validate_walk(load_gfa(path), alignment)
        path.write_text("S\ta\tACGT\nS\tb\tTTTT\nL\ta\t+\tb\t+\t1M\n", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "Longitud GAF inconsistente"):
            validate_walk(load_gfa(path), alignment)

    def test_truth_requires_complete_unique_ids(self):
        path = Path(self.tmp.name) / "truth.tsv"
        path.write_text("id\tinicio\thebra\tlargo_original\terrores\nq\t0\t+\t12\t0\n", encoding="ascii")
        self.assertEqual(load_long_truth(path, self.reads, self.genome)["q"], (0, 12, "+"))
        with self.assertRaises(ValueError):
            load_long_truth(path, {"other": "ACGT"}, self.genome)

    def test_compressed_fasta_is_validated(self):
        path = Path(self.tmp.name) / "reads.fa.gz"
        with gzip.open(path, "wt", encoding="ascii") as handle:
            handle.write(">q\nACGT\n")
        self.assertEqual(dict(load_fasta(path)), {"q": "ACGT"})
        with gzip.open(path, "wt", encoding="ascii") as handle:
            handle.write(">q\nACGT\n>q\nACGT\n")
        with self.assertRaises(ValueError):
            load_fasta(path)

    def test_cli_end_to_end_and_output_protection(self):
        root = Path(self.tmp.name)
        gaf = root / "reads.gaf"
        gaf.write_text("q\t12\t0\t12\t+\t>l>c>r\t12\t0\t12\t12\t12\t60\n", encoding="ascii")
        reads = root / "reads.fa"
        reads.write_text(">q\nACGTGATCTTAC\n", encoding="ascii")
        genome = root / "genome.fa"
        genome.write_text(">genome\nACGTGATCTTAC\n", encoding="ascii")
        truth = root / "truth.tsv"
        truth.write_text("id\tinicio\thebra\tlargo_original\terrores\nq\t0\t+\t12\t0\n", encoding="ascii")
        ranking = root / "ranking.json"
        graph = root / "graph.gfa"
        ranking.write_text(json.dumps({"casos": [{"grafo": str(graph), "politicas": {
            "dqn": {"episodios": [{"orden": [{"zona": "c+"}]}]}}}]}), encoding="utf-8")
        output = root / "result.json"
        command = [sys.executable, str(ROOT / "scripts/comprobar_puentes_largas.py"),
                   "--gfa", str(graph), "--gaf", str(gaf), "--largas", str(reads),
                   "--verdad", str(truth), "--genoma", str(genome), "--ranking", str(ranking),
                   "--salida", str(output), "--flanco", "2"]
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        result = subprocess.run(command, env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(output.read_text())
        self.assertEqual(report["zonas_con_puente_consistente_origen"], 1)
        self.assertEqual(report["comparacion_prefijos"]["dqn"]["media_zonas_consistentes_origen"], 1)
        again = subprocess.run(command, env=env, text=True, capture_output=True)
        self.assertNotEqual(again.returncode, 0)
        self.assertEqual(json.loads(output.read_text()), report)


if __name__ == "__main__":
    unittest.main()

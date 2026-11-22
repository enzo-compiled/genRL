import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from genrl.graph.evidence_case import Candidate, EvidenceCase
from genrl.graph.gfa_parser import Graph, Link, Segment
from genrl.reference.exact_context import exact_link_context
from genrl.reference.verifier import OrientedSegment


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "evaluar_contexto_sintetico.py"
spec = importlib.util.spec_from_file_location("evaluar_contexto_sintetico", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class ExactContextTest(unittest.TestCase):
    def case(self, reference, overlap="2M", left="AACCGG", right="GGTACC",
             left_orientation="+", right_orientation="+"):
        graph = Graph({"a": Segment("a", left, len(left) if left else None),
                       "b": Segment("b", right, len(right) if right else None)},
                      (Link("a", left_orientation, "b", right_orientation, overlap),))
        candidate = Candidate(OrientedSegment("a", left_orientation),
                              OrientedSegment("b", right_orientation))
        return EvidenceCase(graph, (), {"ref": reference}, {}, 0, 2), candidate

    def test_exact_context_distinguishes_multiple_unique_and_absent(self):
        case, candidate = self.case("AACCGGTACCTAACCGGTACC")
        result = exact_link_context(case, candidate, max_examples=1)
        self.assertEqual(result["estado"], "encontrado")
        self.assertEqual(result["ocurrencias_orientadas"], 2)
        self.assertEqual(result["ejemplos"][0],
                         {"referencia": "ref", "inicio": 0, "fin": 10, "hebra": "+",
                          "flanco_antes": "", "flanco_despues": "TAACCGGTACC"})
        self.assertTrue(result["ejemplos_truncados"])
        case, candidate = self.case("AAAGGTACCGGTTAAA")
        result = exact_link_context(case, candidate)
        self.assertEqual(result["ocurrencias_orientadas"], 1)
        self.assertEqual(result["ejemplos"][0]["hebra"], "-")
        self.assertEqual(result["ejemplos"][0]["flanco_antes"], "TTT")
        self.assertEqual(result["ejemplos"][0]["flanco_despues"], "TTT")
        case, candidate = self.case("A" * 50)
        self.assertEqual(exact_link_context(case, candidate)["estado"], "sin_coincidencia_exacta")

    def test_invalid_or_unavailable_context(self):
        for kwargs in ({"overlap": "*"}, {"right": None}, {"right": "TTTACC"}):
            case, candidate = self.case("AACCGGTACC", **kwargs)
            self.assertEqual(exact_link_context(case, candidate)["estado"], "no_evaluable")
        case, candidate = self.case("AACNGGTACC")
        self.assertEqual(exact_link_context(case, candidate)["estado"], "no_evaluable")
        with self.assertRaises(ValueError):
            exact_link_context(case, candidate, max_examples=-1)

    def test_reverse_oriented_segment_and_zero_overlap(self):
        case, candidate = self.case("CCGGTTAC", overlap="0M", left="AACCGG", right="AC",
                                    left_orientation="-")
        result = exact_link_context(case, candidate)
        self.assertEqual(result["estado"], "encontrado")
        self.assertEqual(result["ejemplos"][0]["inicio"], 0)
        self.assertEqual(result["ejemplos"][0]["fin"], 8)

    def test_cli_reports_both_alternatives_without_changing_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "graph.gfa").write_text(
                "S\ta\tAACCGG\nS\tb\tGGTACC\nS\tc\tGGATCC\n"
                "L\ta\t+\tb\t+\t2M\nL\ta\t+\tc\t+\t2M\n")
            (path / "reads.gaf").write_text("")
            (path / "ref.fa").write_text(">ref\nAACCGGTACCTAACCGGTACC\n")
            def segment(name):
                return {"segment": name, "orientation": "+"}
            config = {
                "gfa": "graph.gfa", "gaf": "reads.gaf", "reference": "ref.fa",
                "zones": [{"id": "z", "repeat_segment": "a", "candidates": [
                    {"left": segment("a"), "right": segment("b")},
                    {"left": segment("a"), "right": segment("c")}]}],
                "coverage": {"a": 1}, "unique_coverage": 1, "ont_n50": 10,
                "placements": {"a": [{"reference": "ref", "start": i, "end": i + 6,
                                         "orientation": "+"} for i in (0, 11)]},
                "max_gap": 0, "max_overlap": 2, "join_overlap_mode": "exact",
            }
            (path / "case.json").write_text(json.dumps(config))
            (path / "list.json").write_text('["case.json"]')
            before = {item: item.read_bytes() for item in path.iterdir()}
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            result = subprocess.run([sys.executable, str(SCRIPT), "--case-list", str(path / "list.json")],
                                    env=env, text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)["casos"][0]
            candidates = report["zonas"][0]["candidatos"]
            self.assertTrue(candidates[0]["seleccionado"])
            self.assertEqual(candidates[0]["verificador_actual"], "indeterminada")
            self.assertEqual(candidates[0]["contexto_exacto"]["ocurrencias_orientadas"], 2)
            self.assertEqual(candidates[1]["contexto_exacto"]["estado"], "sin_coincidencia_exacta")
            self.assertEqual(report["seleccionados_por_contexto"], {"encontrado": 1})
            self.assertEqual(report["zonas"][0]["alternativas_encontradas"], 1)
            self.assertEqual(before, {item: item.read_bytes() for item in path.iterdir()})


if __name__ == "__main__":
    unittest.main()

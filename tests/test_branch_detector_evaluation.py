import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from genrl.graph.branch_inventory import inventory_branches
from genrl.graph.gfa_parser import load_gfa


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "evaluar_inventario_bifurcaciones.py"
spec = importlib.util.spec_from_file_location("evaluar_inventario", SCRIPT)
evaluation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluation)


class BranchDetectorEvaluationTest(unittest.TestCase):
    def test_detects_missing_and_incorrect_neighbors(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "graph.gfa"
            path.write_text("S\ta\tAAAA\nS\tb\tAAAA\nS\tc\tAAAA\n"
                            "L\ta\t+\tb\t+\t0M\nL\ta\t+\tc\t+\t0M\n", encoding="ascii")
            graph = load_gfa(path)
            with patch.object(evaluation, "inventory_branches", return_value=[]):
                result = evaluation.evaluate(graph)
            self.assertEqual(result["faltantes"], [["a", "+"]])
            self.assertEqual(result["exhaustividad_topologica"], 0.0)
            self.assertIsNone(result["precision_topologica"])
            branch = inventory_branches(graph)[0]
            branch["salidas"] = branch["salidas"][:1]
            with patch.object(evaluation, "inventory_branches", return_value=[branch]):
                result = evaluation.evaluate(graph)
            self.assertEqual(result["vecindades_discrepantes"], [{"segmento": "a", "orientacion": "+"}])

    def test_explicit_topologies(self):
        examples = (
            ("aislado", [], set()),
            ("lineal", [("a", "+", "b", "+"), ("b", "+", "c", "+")], set()),
            ("bifurcacion", [("a", "+", "b", "+"), ("a", "+", "c", "+")], {("a", "+")}),
            ("inversa", [("b", "+", "a", "+"), ("c", "-", "a", "+")], {("a", "-")}),
            ("burbuja", [("a", "+", "b", "+"), ("a", "+", "c", "+"),
                         ("b", "+", "d", "+"), ("c", "+", "d", "+")],
             {("a", "+"), ("d", "-")}),
            ("duplicado", [("a", "+", "b", "+"), ("b", "-", "a", "-"),
                            ("a", "+", "c", "+")], {("a", "+")}),
            ("ciclo", [("a", "+", "a", "+"), ("a", "+", "b", "+")],
             {("a", "+")}),
            ("orientaciones", [("a", "+", "b", "+"), ("a", "+", "b", "-")],
             {("a", "+")}),
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "caso.gfa"
            for name, edges, expected in examples:
                with self.subTest(topologia=name):
                    path.write_text(
                        "".join(f"S\t{segment}\tAAAA\n" for segment in "abcd")
                        + "".join(f"L\t{a}\t{ao}\t{b}\t{bo}\t0M\n" for a, ao, b, bo in edges),
                        encoding="ascii",
                    )
                    graph = load_gfa(path)
                    actual = {(z["segmento"], z["orientacion"]) for z in inventory_branches(graph)}
                    self.assertEqual(actual, expected)
                    report = evaluation.evaluate(graph)
                    self.assertEqual(report["esperadas"], len(expected))
                    self.assertEqual(report["faltantes"], [])
                    self.assertEqual(report["adicionales"], [])
                    self.assertEqual(report["vecindades_discrepantes"], [])
                    self.assertEqual(report["registros_duplicados"], 0)
                    self.assertEqual(report["precision_topologica"], 1.0 if expected else None)
                    self.assertEqual(report["exhaustividad_topologica"], 1.0 if expected else None)

    def test_cli_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            graph = Path(tmp) / "graph.gfa"
            graph.write_text("S\ta\tAAAA\nS\tb\tAAAA\nS\tc\tAAAA\n"
                             "L\ta\t+\tb\t+\t0M\nL\ta\t+\tc\t+\t0M\n", encoding="ascii")
            output = Path(tmp) / "evaluation.json"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            cmd = [sys.executable, str(SCRIPT), str(graph), "--salida", str(output)]
            first = subprocess.run(cmd, capture_output=True, text=True, env=env)
            self.assertEqual(first.returncode, 0, first.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["esperadas"], 1)
            self.assertEqual(report["coincidentes"], 1)
            second = subprocess.run(cmd, capture_output=True, text=True, env=env)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), report)


if __name__ == "__main__":
    unittest.main()

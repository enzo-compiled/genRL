import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from genrl.graph.evidence_config import load_evidence_config

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "analizar_orden_evidence.py"
spec = importlib.util.spec_from_file_location("analizar_orden_evidence", SCRIPT)
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


class OrderAnalysisTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "graph.gfa").write_text(
            "".join(f"S\t{x}\tAAAA\n" for x in "abcdef")
            + "L\ta\t+\tb\t+\t0M\nL\ta\t+\tc\t+\t0M\n"
              "L\td\t+\te\t+\t0M\nL\td\t+\tf\t+\t0M\n")
        (self.root / "reads.gaf").write_text(
            "r1\t8\t0\t8\t+\t>a>b\t8\t0\t8\t8\t8\t60\n"
            "r2\t8\t0\t8\t+\t>d>e\t8\t0\t8\t8\t8\t60\n")
        (self.root / "ref.fa").write_text(">ref\n" + "A" * 100 + "\n")
        def segment(name):
            return {"segment": name, "orientation": "+"}
        config = {
            "gfa": "graph.gfa", "gaf": "reads.gaf", "reference": "ref.fa",
            "coverage": {"a": 10, "d": 10}, "unique_coverage": 10,
            "ont_n50": 10, "max_gap": 0, "max_overlap": 0,
            "zones": [
                {"id": "z1", "repeat_segment": "a", "candidates": [
                    {"left": segment("a"), "right": segment("b")},
                    {"left": segment("a"), "right": segment("c")}]},
                {"id": "z2", "repeat_segment": "d", "candidates": [
                    {"left": segment("d"), "right": segment("e")},
                    {"left": segment("d"), "right": segment("f")}]},
            ],
            "placements": {
                name: [{"reference": "ref", "start": start, "end": start + 4, "orientation": "+"}]
                for name, start in (("a", 0), ("b", 4), ("d", 20), ("e", 40))
            },
        }
        (self.root / "case.json").write_text(json.dumps(config))
        (self.root / "list.json").write_text('["case.json"]')

    def test_orders_and_discount(self):
        case, inputs = load_evidence_config(self.root / "case.json")
        before = {path: path.read_bytes() for path in inputs}
        report = analysis.analyze_case(case, 0.99)
        self.assertEqual(report["ordenes_evaluados"], 2)
        self.assertEqual(report["zonas_con_soporte_lecturas"], 2)
        self.assertEqual(report["estados_union"], {"compatible": 1, "incompatible": 1})
        self.assertAlmostEqual(report["suma_sin_descuento"]["diferencia"], 0)
        self.assertGreater(report["retorno_descontado"]["diferencia"], 0.08)
        self.assertEqual(report["retorno_descontado"]["orden_maximo"], ["z1", "z2"])
        self.assertEqual(before, {path: path.read_bytes() for path in inputs})
        self.assertAlmostEqual(analysis.analyze_case(case, 1)["retorno_descontado"]["diferencia"], 0)
        skipped = analysis.analyze_case(case, 0.99, max_zones=1)
        self.assertEqual(skipped["estado"], "no_evaluado")
        self.assertEqual(skipped["estados_union"], {"compatible": 1, "incompatible": 1})
        self.assertNotIn("ordenes", skipped)

    def test_cli_and_invalid_parameters(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        command = [sys.executable, str(SCRIPT), "--case-list", str(self.root / "list.json")]
        result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["casos"][0]["ordenes_evaluados"], 2)
        summary = subprocess.run(command + ["--resumen"], env=env, text=True,
                                 capture_output=True, timeout=30)
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertNotIn("ordenes", json.loads(summary.stdout)["casos"][0])
        for options in (["--gamma", "nan"], ["--max-zonas", "7"]):
            result = subprocess.run(command + options, env=env, text=True, capture_output=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()

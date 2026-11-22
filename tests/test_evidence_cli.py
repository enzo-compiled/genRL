import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class EvidenceCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.write("graph.gfa", "S\ta\tAAAA\nS\tb\tCCCC\nS\tc\tGGGG\nL\ta\t+\tb\t+\t0M\nL\ta\t+\tc\t+\t0M\n")
        self.write("reads.gaf", "r1\t8\t0\t8\t+\t>a>b\t8\t0\t8\t8\t8\t60\n")
        self.write("reference.fa", ">chr\n" + "A" * 24 + "\n")
        self.write("hic.tsv", "node_a\tnode_b\tcontacts\na\tb\t0\na\tc\t10\n")
        self.config = {
            "gfa": "graph.gfa", "gaf": "reads.gaf", "reference": "reference.fa",
            "unique_coverage": 10, "ont_n50": 10, "coverage": {"a": 10},
            "max_gap": 0, "max_overlap": 0, "hic": {"path": "hic.tsv", "scale": 10},
            "zones": [{"id": "z", "repeat_segment": "a", "candidates": [
                {"left": {"segment": "a", "orientation": "+"}, "right": {"segment": "b", "orientation": "+"}},
                {"left": {"segment": "a", "orientation": "+"}, "right": {"segment": "c", "orientation": "+"}},
            ]}],
            "placements": {
                "a": [{"reference": "chr", "start": 0, "end": 4, "orientation": "+"}],
                "b": [{"reference": "chr", "start": 4, "end": 8, "orientation": "+"}],
                "c": [{"reference": "chr", "start": 16, "end": 20, "orientation": "+"}],
            },
        }
        self.write_config()

    def write(self, name, content):
        path = self.path / name
        path.write_text(content, encoding="utf-8")
        return path

    def write_config(self):
        return self.write("case.json", json.dumps(self.config))

    def run_cli(self, script, *args, success=True):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        result = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
                                cwd=self.path, env=env, text=True, capture_output=True, timeout=120)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def test_roundtrip_evaluation_and_inputs_unchanged(self):
        paths = [self.path / name for name in ("graph.gfa", "reads.gaf", "reference.fa", "hic.tsv", "case.json")]
        before = {path: path.read_bytes() for path in paths}
        model = self.path / "local.zip"
        resumed = self.path / "resumed.zip"
        self.run_cli("train.py", "--scenario", "evidence", "--case-config", paths[-1],
                     "--timesteps", "120", "--device", "cpu", "--output", model)
        self.assertTrue(model.is_file())
        self.run_cli("train.py", "--scenario", "evidence", "--case-config", paths[-1],
                     "--timesteps", "8", "--device", "cpu", "--pretrained", model, "--output", resumed)
        result = self.run_cli("evaluate.py", resumed, "--scenario", "evidence",
                              "--case-config", paths[-1], "--device", "cpu")
        report = json.loads(result.stdout.splitlines()[-1])
        self.assertEqual(report["cases"], 1)
        self.assertEqual(report["join_status"], {"compatible": 1, "incompatible": 0, "indeterminada": 0})
        self.assertEqual(report["continuity"][0]["n50_before"], 4)
        self.assertEqual(report["continuity"][0]["n50_after"], 8)
        self.assertAlmostEqual(report["continuity"][0]["normalized_delta"], 1 / 3)
        self.assertEqual(before, {path: path.read_bytes() for path in paths})
        comparison = self.run_cli("comparar_politicas.py", resumed, "--scenario", "evidence",
                                  "--case-config", paths[-1], "--random-repeats", "3")
        report = json.loads(comparison.stdout.splitlines()[-1])
        self.assertEqual(report["casos_distintos"], 1)
        self.assertEqual(report["politicas"]["azar"]["resultados"], {"compatible": 3})
        self.assertEqual(report["politicas"]["dqn"]["primeras_decisiones"], {"compatible": 1})
        self.assertEqual(before, {path: path.read_bytes() for path in paths})

        self.config["placements"]["b"][0]["start"] = 16
        self.config["placements"]["b"][0]["end"] = 20
        self.write_config()
        result = self.run_cli("evaluate.py", resumed, "--scenario", "evidence", "--case-config", paths[-1])
        self.assertEqual(json.loads(result.stdout.splitlines()[-1])["join_status"]["incompatible"], 1)
        del self.config["placements"]["b"]
        self.write_config()
        result = self.run_cli("evaluate.py", resumed, "--scenario", "evidence", "--case-config", paths[-1])
        self.assertEqual(json.loads(result.stdout.splitlines()[-1])["join_status"]["indeterminada"], 1)
        comparison = self.run_cli("comparar_politicas.py", resumed, "--scenario", "evidence",
                                  "--case-config", paths[-1], "--random-repeats", "2")
        report = json.loads(comparison.stdout.splitlines()[-1])
        self.assertEqual(report["politicas"]["azar"]["resultados"], {"indeterminada": 2})
        self.write("graph.gfa", "S\ta\tAAAA\nS\tb\tCCCC\nS\tc\tGGGG\nL\ta\t+\tb\t+\t*\nL\ta\t+\tc\t+\t*\n")
        self.write("reads.gaf", "")
        result = self.run_cli("evaluate.py", resumed, "--scenario", "evidence", "--case-config", paths[-1])
        metrics = json.loads(result.stdout.splitlines()[-1])["continuity"][0]
        self.assertEqual(metrics["status_after"], "indeterminada")
        self.assertIsNone(metrics["n50_after"])
        self.assertIsNone(metrics["normalized_delta"])

    def test_cli_rejects_bad_config_and_input_overwrite(self):
        case = self.path / "case.json"
        result = self.run_cli("train.py", "--scenario", "evidence", "--timesteps", "1", success=False)
        self.assertIn("--case-config", result.stderr)
        result = self.run_cli("train.py", "--case-config", case, "--timesteps", "1", success=False)
        self.assertIn("--case-config", result.stderr)
        original = (self.path / "graph.gfa").read_bytes()
        output = self.path / "graph.gfa.zip"
        output.symlink_to(self.path / "graph.gfa")
        result = self.run_cli("train.py", "--scenario", "evidence", "--case-config", case,
                              "--timesteps", "1", "--output", output, success=False)
        self.assertIn("no puede sobrescribir", result.stderr)
        self.assertEqual(original, (self.path / "graph.gfa").read_bytes())
        result = self.run_cli("train.py", "--scenario", "evidence", "--case-config", case,
                              "--timesteps", "1", "--output", self.path / "graph.gfa", success=False)
        self.assertIn("no puede sobrescribir", result.stderr)
        self.assertEqual(original, (self.path / "graph.gfa").read_bytes())
        pretrained = self.write("pretrained.zip", "checkpoint anterior")
        result = self.run_cli("train.py", "--scenario", "evidence", "--case-config", case,
                              "--timesteps", "1", "--pretrained", pretrained,
                              "--output", self.path / "pretrained", success=False)
        self.assertIn("no puede sobrescribir", result.stderr)
        self.assertEqual(pretrained.read_text(encoding="utf-8"), "checkpoint anterior")
        self.config["unique_coverge"] = 10
        self.write_config()
        result = self.run_cli("evaluate.py", "missing.zip", "--scenario", "evidence",
                              "--case-config", case, success=False)
        self.assertIn("unique_coverge", result.stderr)

    def test_synthetic_cli_remains_available(self):
        model = self.path / "synthetic.zip"
        self.run_cli("train.py", "--scenario", "coupled", "--timesteps", "5", "--output", model)
        result = self.run_cli("evaluate.py", model, "--scenario", "coupled")
        self.assertIn("Casos: 100, transiciones correctas:", result.stdout)


if __name__ == "__main__":
    unittest.main()

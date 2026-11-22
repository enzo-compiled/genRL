import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from genrl.graph.evidence_config import load_evidence_config
from genrl.prototypes.synthetic.reads import reverse_complement
from genrl.reference.verifier import check_join


ROOT = Path(__file__).resolve().parents[1]


class AdaptarEvidenciaTest(unittest.TestCase):
    def run_script(self, script, *args, ok=True):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        result = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
                                cwd=ROOT, env=env, text=True, capture_output=True, timeout=120)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def test_synthetic_to_evidence_training_and_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.run_script("preparar_grafos_sinteticos.py", "--salida", root / "data")
            source = root / "data/train/caso-0000"
            original = {p: p.read_bytes() for p in source.iterdir() if p.is_file()}
            output = root / "evidence"
            result = self.run_script("adaptar_evidencia_sintetica.py", "--caso", source,
                                     "--salida", output, "--cobertura-unica", "4")
            self.assertIn("zonas con soporte: 1/1", result.stdout)
            config = json.loads((output / "case.json").read_text())
            self.assertEqual(config["support_mode"], "partial")
            self.assertEqual(config["join_overlap_mode"], "exact")
            self.assertNotIn("hic", config)
            case, _ = load_evidence_config(output / "case.json")
            self.assertGreater(case.zones[0][1][2], 0)
            self.assertEqual(case.zones[0][1][6], 0)
            candidate = case.zones[0][3]
            self.assertTrue(any(len(case.placements.get(segment, ())) != 1
                                for segment in (candidate.left.segment, candidate.right.segment)))
            status = check_join(candidate.left, candidate.right, placements=case.placements,
                                reference=case.reference, max_gap=case.max_gap, max_overlap=case.max_overlap)
            self.assertEqual(status.status, "indeterminada")
            reference = next(iter(case.reference.values()))
            for segment, placements in case.placements.items():
                sequence = case.graph.segments[segment].sequence
                for placement in placements:
                    expected = sequence if placement.orientation == "+" else reverse_complement(sequence)
                    self.assertEqual(reference[placement.start:placement.end], expected)
            model = root / "model.zip"
            self.run_script("train.py", "--scenario", "evidence", "--case-config", output / "case.json",
                            "--timesteps", "5", "--device", "cpu", "--output", model)
            evaluated = self.run_script("evaluate.py", model, "--scenario", "evidence",
                                        "--case-config", output / "case.json", "--device", "cpu")
            report = json.loads(evaluated.stdout.splitlines()[-1])
            self.assertEqual(report["cases"], 1)
            self.assertEqual(sum(report["join_status"].values()), len(case.zones))
            self.assertEqual(original, {p: p.read_bytes() for p in original})
            altered = root / "altered"
            shutil.copytree(source, altered)
            (altered / "genoma.fa").write_text(">genoma\n" + "A" * len(reference) + "\n")
            output2 = root / "evidence2"
            self.run_script("adaptar_evidencia_sintetica.py", "--caso", altered,
                            "--salida", output2, "--cobertura-unica", "4")
            config2 = json.loads((output2 / "case.json").read_text())
            self.assertEqual(config["zones"], config2["zones"])
            self.assertEqual(config["coverage"], config2["coverage"])
            self.assertEqual((output / "lecturas.gaf").read_bytes(), (output2 / "lecturas.gaf").read_bytes())
            case2, _ = load_evidence_config(output2 / "case.json")
            self.assertEqual(case.zones, case2.zones)
            retry = self.run_script("adaptar_evidencia_sintetica.py", "--caso", source,
                                    "--salida", output, "--cobertura-unica", "4", ok=False)
            self.assertIn("ya existe", retry.stderr)

    def test_no_branch_is_explicit_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            source.mkdir()
            (source / "grafo.gfa").write_text("S\ta\tACGT\nS\tb\tGTTT\nL\ta\t+\tb\t+\t2M\n")
            (source / "lecturas.fa").write_text(">r\nACGTTT\n")
            (source / "genoma.fa").write_text(">ref\nACGTTT\n")
            output = Path(tmp) / "output"
            result = self.run_script("adaptar_evidencia_sintetica.py", "--caso", source,
                                     "--salida", output, "--cobertura-unica", "1", ok=False)
            self.assertIn("no contiene bifurcaciones", result.stderr)
            self.assertFalse(output.exists())

    def test_batch_prepares_splits_and_reports_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output = root / "data", root / "evidence"
            self.run_script("preparar_grafos_sinteticos.py", "--salida", source)
            result = self.run_script("adaptar_conjunto_sintetico.py", "--conjunto", source,
                                     "--salida", output, "--cobertura-unica", "4")
            self.assertIn("zonas sin soporte", result.stdout)
            from genrl.graph.evidence_config import load_evidence_list
            for split, count in (("train", 3), ("validacion", 1), ("prueba", 1)):
                cases, _, _ = load_evidence_list(output / f"{split}.json")
                self.assertEqual(len(cases), count)
            result = self.run_script("adaptar_conjunto_sintetico.py", "--conjunto", source,
                                     "--salida", output, "--cobertura-unica", "4", ok=False)
            self.assertIn("ya existe", result.stderr)
            broken = root / "broken"
            (source / "train/caso-0000/grafo.gfa").write_text(
                "S\ta\tACGT\nS\tb\tGTTT\nL\ta\t+\tb\t+\t2M\n")
            result = self.run_script("adaptar_conjunto_sintetico.py", "--conjunto", source,
                                     "--salida", broken, "--cobertura-unica", "4", ok=False)
            self.assertIn("caso-0000", result.stderr)
            self.assertIn("adaptación fallida", result.stderr)
            self.assertFalse((broken / "train.json").exists())


if __name__ == "__main__":
    unittest.main()

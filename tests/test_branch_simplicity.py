import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from genrl.graph.branch_simplicity import group_by_simplicity
from genrl.graph.branch_inventory import inventory_branches
from genrl.graph.gfa_parser import load_gfa

ROOT = Path(__file__).resolve().parents[1]


class BranchSimplicityTest(unittest.TestCase):
    def test_groups_ties_and_no_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "graph.gfa"
            path.write_text(
                "".join(f"S\t{x}\tAAAA\n" for x in "abcdefghijklmn")
                + "L\ta\t+\tb\t+\t0M\nL\tb\t+\tc\t+\t0M\nL\tb\t+\td\t+\t0M\n"
                + "L\te\t+\tf\t+\t0M\nL\tf\t+\tg\t+\t0M\nL\tf\t+\th\t+\t0M\n"
                + "L\ti\t+\tj\t+\t0M\nL\tk\t+\tj\t+\t0M\n"
                + "L\tj\t+\tl\t+\t0M\nL\tj\t+\tm\t+\t0M\n"
                + "L\tn\t+\tc\t+\t0M\nL\tn\t+\td\t+\t0M\n",
                encoding="ascii",
            )
            result = group_by_simplicity(load_gfa(path))
            groups = {g["producto"]: {(b["segmento"], b["orientacion"])
                                      for b in g["bifurcaciones"]} for g in result["grupos"]}
            self.assertEqual(list(groups), sorted(groups))
            self.assertIn(("b", "+"), groups[2])
            self.assertIn(("f", "+"), groups[2])
            self.assertIn(("j", "+"), groups[4])
            self.assertIn(("n", "+"), {(b["segmento"], b["orientacion"])
                                         for b in result["sin_puntuacion"]})
            all_branches = sum(g["cantidad"] for g in result["grupos"]) + result["cantidad_sin_puntuacion"]
            self.assertEqual(all_branches, len(inventory_branches(load_gfa(path))))

    def test_cli_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "graph.gfa"
            path.write_text("S\ta\tAAAA\nS\tb\tCCCC\nS\tc\tGGGG\n"
                            "L\ta\t+\tb\t+\t0M\nL\ta\t+\tc\t+\t0M\n", encoding="ascii")
            output = Path(tmp) / "report.json"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            command = [sys.executable, str(ROOT / "scripts/medir_simplicidad.py"),
                       str(path), "--salida", str(output)]
            first = subprocess.run(command, env=env, text=True, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["bifurcaciones_orientadas"], 1)
            self.assertEqual(report["cantidad_sin_puntuacion"], 1)
            self.assertEqual(report["grupos"], [])
            second = subprocess.run(command, env=env, text=True, capture_output=True)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), report)


if __name__ == "__main__":
    unittest.main()

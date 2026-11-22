import json
from collections import Counter
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from genrl.graph.gfa_parser import load_gfa
from genrl.prototypes.synthetic.reads import reverse_complement


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "preparar_grafos_sinteticos.py"


class PrepararGrafosTest(unittest.TestCase):
    def run_script(self, directory, *extra):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--salida", str(directory),
             "--genoma", "400", "--repeticion", "30", "--copias", "2",
             "--lectura", "60", "--cobertura", "12", "--k", "11",
             "--minimo", "1", *extra],
            cwd=ROOT, text=True, capture_output=True, timeout=30,
        )

    def test_preparacion_reproducible_y_verdad_separada(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "primero", Path(tmp) / "segundo"
            for output in (first, second):
                result = self.run_script(output)
                self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((first / "manifest.json").read_text(encoding="utf-8"))
            cases = manifest["casos"]
            self.assertEqual([case["conjunto"] for case in cases],
                             ["train", "train", "train", "validacion", "prueba"])
            self.assertEqual(len({case["semilla_genoma"] for case in cases}), len(cases))
            for case in cases:
                folder = first / case["directorio"]
                genome = (folder / "genoma.fa").read_text().splitlines()[1]
                lines = (folder / "lecturas.fa").read_text().splitlines()
                reads = dict(zip((line[1:] for line in lines[::2]), lines[1::2]))
                truth = (folder / "verdad_lecturas.tsv").read_text().splitlines()
                self.assertEqual(len(reads), case["lecturas_hebra_positiva"])
                self.assertEqual(len(truth), len(reads) + 1)
                for row in truth[1:]:
                    name, start, strand, errors = row.split("\t")
                    expected = genome[int(start):int(start) + 60]
                    self.assertEqual(strand, "+")
                    self.assertEqual(int(errors), 0)
                    self.assertEqual(reads[name], reverse_complement(expected) if strand == "-" else expected)
                intervals = (folder / "repeticiones.tsv").read_text().splitlines()[1:]
                copies = [genome[int(start):int(end)] for start, end in
                          (row.split("\t") for row in intervals)]
                self.assertEqual(len(copies), 2)
                self.assertEqual(copies[0], copies[1])
                graph = load_gfa(folder / "grafo.gfa")
                self.assertEqual(len(graph.segments), case["unitigs"])
                self.assertEqual(len(graph.links), case["enlaces"])
                self.assertEqual(case["unitigs_con_multiples_salidas"],
                                 sum(count > 1 for count in Counter(link.source for link in graph.links).values()))
                self.assertEqual(case["unitigs_con_multiples_entradas"],
                                 sum(count > 1 for count in Counter(link.target for link in graph.links).values()))
                for link in graph.links:
                    self.assertEqual(link.overlap, "10M")
                    self.assertEqual(graph.segments[link.source].sequence[-10:],
                                     graph.segments[link.target].sequence[:10])
            paths = [path.relative_to(first) for path in first.rglob("*") if path.is_file()]
            self.assertEqual(set(paths), {path.relative_to(second) for path in second.rglob("*") if path.is_file()})
            for path in paths:
                self.assertEqual((first / path).read_bytes(), (second / path).read_bytes())

    def test_no_sobrescribe_y_rechaza_parametros_invalidos(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "existente"
            output.mkdir()
            marker = output / "dato"
            marker.write_text("original")
            result = self.run_script(output)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ya existe", result.stderr)
            self.assertEqual(marker.read_text(), "original")
            invalid = Path(tmp) / "invalido"
            result = self.run_script(invalid, "--error", "nan")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("inválidos", result.stderr)
            self.assertFalse(invalid.exists())

    def test_grafo_vacio_es_error_explicito(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_script(Path(tmp) / "salida", "--minimo", "100000")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no hay k-mers", result.stderr)
            self.assertIn("salida parcial", result.stderr)

    def test_multiple_families_written_in_manifest_and_truth(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "familias"
            result = self.run_script(output, "--familias", "2")
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertEqual(manifest["parametros"]["familias"], 2)
            folder = output / manifest["casos"][0]["directorio"]
            genome = (folder / "genoma.fa").read_text().splitlines()[1]
            intervals = (folder / "repeticiones.tsv").read_text().splitlines()[1:]
            copies = [genome[int(start):int(end)] for start, end in
                      (row.split("\t") for row in intervals)]
            self.assertEqual(len(copies), 4)
            self.assertEqual(copies[0], copies[1])
            self.assertEqual(copies[2], copies[3])
            self.assertNotEqual(copies[0], copies[2])


if __name__ == "__main__":
    unittest.main()

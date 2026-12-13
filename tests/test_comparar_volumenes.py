import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def ejecutar(script, *args):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
                          cwd=ROOT, env=env, text=True, capture_output=True, timeout=240)


class CompararVolumenesTest(unittest.TestCase):
    def test_menos_lecturas_dan_peor_recuperacion(self):
        with tempfile.TemporaryDirectory() as carpeta:
            base = Path(carpeta)
            simulacion = ejecutar("simular_lecturas_realistas.py", "--salida", base / "datos", "--genoma", 30000,
                                  "--repeticion", 600, "--copias", 2, "--familias", 1, "--divergencia", 0,
                                  "--largo-minimo-larga", 3000, "--largo-medio-larga", 5000,
                                  "--cobertura-corta", 30, "--cobertura-larga", 5)
            self.assertEqual(simulacion.returncode, 0, simulacion.stderr)
            resultado = ejecutar("comparar_volumenes.py", "--datos", base / "datos", "--salida", base / "volumenes",
                                 "--volumenes", 6000, 3000, 1500, "--largas", base / "datos" / "largas.fasta.gz")
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            with open(base / "volumenes" / "resumen.csv", encoding="utf-8") as archivo:
                filas = list(csv.DictReader(archivo))
            self.assertEqual([int(f["lecturas"]) for f in filas], [6000, 3000, 1500])
            self.assertEqual({int(f["k"]) for f in filas}, {31})
            self.assertTrue(all(int(f["unitigs"]) >= 0 and int(f["largo_total"]) >= 0 for f in filas))
            recuperacion = [float(f["recuperacion"]) for f in filas]
            self.assertGreater(recuperacion[0], 0.99)
            self.assertEqual(recuperacion, sorted(recuperacion, reverse=True))
            self.assertEqual(int(filas[0]["unitigs_falsos"]), 0)
            self.assertTrue((base / "volumenes" / "comparacion_volumenes.png").is_file())
            self.assertTrue((base / "volumenes" / "grafo_6000.gfa").is_file())
            # no se sobrescribe una salida existente
            repetido = ejecutar("comparar_volumenes.py", "--datos", base / "datos", "--salida", base / "volumenes",
                                "--volumenes", 3000)
            self.assertNotEqual(repetido.returncode, 0)
            # pedir más lecturas de las que hay
            demasiado = ejecutar("comparar_volumenes.py", "--datos", base / "datos", "--salida", base / "otro",
                                 "--volumenes", 10 ** 6)
            self.assertNotEqual(demasiado.returncode, 0)
            self.assertIn("genera más datos", demasiado.stderr)

            barrido = ejecutar("comparar_volumenes.py", "--datos", base / "datos",
                               "--salida", base / "k-bajo", "--volumenes", 6000, 3000, 1500,
                               "--k-valores", 5, 9, 11)
            self.assertEqual(barrido.returncode, 0, barrido.stderr)
            with open(base / "k-bajo" / "resumen.csv", encoding="utf-8") as archivo:
                filas_barrido = list(csv.DictReader(archivo))
            self.assertEqual(len(filas_barrido), 9)
            self.assertEqual({int(f["k"]) for f in filas_barrido}, {5, 9, 11})
            self.assertEqual({int(f["lecturas"]) for f in filas_barrido}, {1500, 3000, 6000})
            self.assertTrue(all(int(f["unitigs"]) >= 0 and int(f["largo_total"]) >= 0
                                and int(f["n50_unitigs"]) >= 0 for f in filas_barrido))
            for k in (5, 9, 11):
                self.assertTrue((base / "k-bajo" / f"grafo_3000_k{k}.gfa").is_file())
            self.assertTrue((base / "k-bajo" / "comparacion_volumenes.png").is_file())


if __name__ == "__main__":
    unittest.main()

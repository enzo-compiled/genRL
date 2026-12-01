import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import unittest

from genrl.bruijn.gfa import escribir_gfa
from genrl.bruijn.grafo import compactar_unitigs, construir_grafo, plegar_hebras
from genrl.bruijn.kmers import complemento_inverso, contar_kmers
from genrl.graph.alignment_parser import load_gaf
from genrl.graph.evidence_case import Candidate, _counts
from genrl.graph.evidence_config import load_evidence_config
from genrl.graph.gfa_parser import load_gfa
from genrl.prototypes.synthetic.realistic_reads import escribir_fasta, simular_largas
from genrl.reference.verifier import OrientedSegment

ROOT = Path(__file__).resolve().parents[1]


def secuencia_al_azar(largo, semilla):
    azar = random.Random(semilla)
    return "".join(azar.choice("ACGT") for _ in range(largo))


def ejecutar(script, *args):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    resultado = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
                               cwd=ROOT, env=env, text=True, capture_output=True, timeout=240)
    assert resultado.returncode == 0, resultado.stderr
    return resultado.stdout


class ConteoSpanningTest(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        base = Path(self.carpeta.name)
        gfa = base / "grafo.gfa"
        gfa.write_text("H\tVN:Z:1.0\n" + "".join(f"S\t{n}\t{secuencia_al_azar(100, i)}\n"
                                                 for i, n in enumerate("ABC"))
                       + "L\tA\t+\tB\t+\t10M\nL\tA\t+\tC\t+\t10M\n", encoding="ascii")
        # lecturas con errores: coincidencias < bloque y largos distintos
        gaf = base / "largas.gaf"
        gaf.write_text(
            "r1\t200\t5\t150\t+\t>A>B\t190\t40\t150\t120\t145\t60\n"      # cruza A->B con 50 bases a cada lado
            "r2\t200\t5\t70\t+\t>A>B\t190\t40\t105\t60\t65\t60\n"         # llega solo 5 bases despues del enlace
            "r3\t200\t5\t90\t+\t>A>C\t190\t85\t170\t70\t85\t60\n"         # empieza dentro del solapamiento
            "r4\t200\t5\t120\t-\t<B<A\t190\t40\t150\t100\t115\t60\n",     # A->B recorrido al reves
            encoding="ascii")
        self.grafo = load_gfa(gfa)
        self.alineamientos = load_gaf(gaf, self.grafo)
        self.candidatos = (Candidate(OrientedSegment("A", "+"), OrientedSegment("B", "+")),
                           Candidate(OrientedSegment("A", "+"), OrientedSegment("C", "+")))

    def tearDown(self):
        self.carpeta.cleanup()

    def test_spanning_cuenta_lecturas_aproximadas_que_cruzan(self):
        self.assertEqual(_counts(self.alineamientos, self.candidatos, self.grafo, "spanning", 20), (2, 0))

    def test_spanning_con_flanco_mayor_descarta_las_que_llegan_justo(self):
        self.assertEqual(_counts(self.alineamientos, self.candidatos, self.grafo, "spanning", 60), (0, 0))

    def test_los_modos_anteriores_no_cambian_con_lecturas_aproximadas(self):
        self.assertEqual(_counts(self.alineamientos, self.candidatos, self.grafo, "partial"), (0, 0))
        self.assertEqual(_counts(self.alineamientos, self.candidatos, self.grafo, "complete"), (0, 0))


class EvidenciaLargasTest(unittest.TestCase):
    def test_repeticion_directa_de_punta_a_punta(self):
        with tempfile.TemporaryDirectory() as carpeta:
            base = Path(carpeta)
            ejecutar("simular_lecturas_realistas.py", "--salida", base / "datos", "--genoma", 30000,
                     "--repeticion", 600, "--copias", 3, "--familias", 1, "--divergencia", 0,
                     "--largo-minimo-larga", 3000, "--largo-medio-larga", 5000,
                     "--cobertura-corta", 20, "--cobertura-larga", 10)
            ejecutar("preparar_caso_realista.py", "--datos", base / "datos", "--salida", base / "caso")
            salida = ejecutar("adaptar_evidencia_sintetica.py", "--caso", base / "caso",
                              "--salida", base / "evidencia", "--cobertura-unica", 15,
                              "--ambas-hebras", "--largas", base / "datos" / "largas.fasta.gz")
            con_soporte = int(re.search(r"zonas con soporte: (\d+)/", salida).group(1))
            self.assertGreater(con_soporte, 0)
            configuracion = json.loads((base / "evidencia" / "case.json").read_text())
            self.assertEqual(configuracion["support_mode"], "spanning")
            self.assertEqual(configuracion["min_flank"], 20)
            caso, _ = load_evidence_config(base / "evidencia" / "case.json")
            self.assertGreater(len(caso.zones), 0)

            # valores invalidos en la configuracion
            ruta = base / "evidencia" / "case.json"
            for campo, valor in (("min_flank", -1), ("support_mode", "otro")):
                malo = dict(configuracion, **{campo: valor})
                ruta_mala = base / "evidencia" / "malo.json"
                ruta_mala.write_text(json.dumps(malo), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_evidence_config(ruta_mala)

    def test_repeticion_invertida_usa_enlaces_con_menos(self):
        repeticion = secuencia_al_azar(200, 1)
        genoma = (secuencia_al_azar(400, 2) + repeticion + secuencia_al_azar(400, 3)
                  + secuencia_al_azar(100, 4) + secuencia_al_azar(400, 5)
                  + complemento_inverso(repeticion) + secuencia_al_azar(400, 6))
        lecturas = []
        for numero, inicio in enumerate(range(0, len(genoma) - 100 + 1, 10)):
            lectura = genoma[inicio:inicio + 100]
            lecturas.append(lectura if numero % 2 == 0 else complemento_inverso(lectura))
        k = 21
        conteo = contar_kmers(lecturas, k, ambas_hebras=True)
        segmentos, enlaces = plegar_hebras(*compactar_unitigs(construir_grafo(conteo, 1), k))
        self.assertTrue(any("-" in (oi, oj) for _, oi, _, oj in enlaces))
        with tempfile.TemporaryDirectory() as carpeta:
            base = Path(carpeta)
            caso = base / "caso"
            caso.mkdir()
            escribir_gfa(caso / "grafo.gfa", segmentos, enlaces, k)
            escribir_fasta(caso / "lecturas.fa", [(f"c{i}", l) for i, l in enumerate(lecturas)])
            escribir_fasta(caso / "genoma.fa", [("genoma", genoma)])
            largas = simular_largas(genoma, largo_minimo=600, largo_medio=900, cobertura=15,
                                    error=0.03, semilla=3)
            escribir_fasta(base / "largas.fa", [(l["nombre"], l["secuencia"]) for l in largas])
            salida = ejecutar("adaptar_evidencia_sintetica.py", "--caso", caso, "--salida", base / "evidencia",
                              "--cobertura-unica", 5, "--ambas-hebras", "--largas", base / "largas.fa")
            self.assertRegex(salida, r"zonas con soporte: [1-9]\d*/")
            configuracion = json.loads((base / "evidencia" / "case.json").read_text())
            orientaciones = {candidato[lado]["orientation"]
                             for zona in configuracion["zones"] for candidato in zona["candidates"]
                             for lado in ("left", "right")}
            self.assertIn("-", orientaciones)
            load_evidence_config(base / "evidencia" / "case.json")


if __name__ == "__main__":
    unittest.main()

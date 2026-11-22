import random
import tempfile
import unittest
from pathlib import Path

from genrl.bruijn.gfa import escribir_gfa
from genrl.bruijn.grafo import compactar_unitigs, construir_grafo
from genrl.bruijn.kmers import contar_kmers, leer_lecturas
from genrl.graph.gfa_parser import load_gfa


def secuencia_al_azar(largo, semilla):
    azar = random.Random(semilla)
    return "".join(azar.choice("ACGT") for _ in range(largo))


def armar(lecturas, k, minimo=1):
    conteo = contar_kmers(lecturas, k)
    return compactar_unitigs(construir_grafo(conteo, minimo), k)


class DeBruijnTest(unittest.TestCase):
    def test_contar_kmers_ignora_n(self):
        conteo = contar_kmers(["ACGTN", "ACGT"], 3)
        self.assertEqual(conteo["ACG"], 2)
        self.assertEqual(conteo["CGT"], 2)
        self.assertNotIn("GTN", conteo)

    def test_secuencia_lineal_da_un_solo_unitig(self):
        genoma = secuencia_al_azar(200, 1)
        lecturas = [genoma[0:80], genoma[60:140], genoma[120:200]]
        secuencias, enlaces = armar(lecturas, 21)
        self.assertEqual(secuencias, [genoma])
        self.assertEqual(enlaces, [])

    def test_repeticion_genera_bifurcacion(self):
        repeticion = secuencia_al_azar(40, 1)
        izquierda1, izquierda2 = secuencia_al_azar(60, 2), secuencia_al_azar(60, 3)
        derecha1, derecha2 = secuencia_al_azar(60, 4), secuencia_al_azar(60, 5)
        lecturas = [izquierda1 + repeticion + derecha1, izquierda2 + repeticion + derecha2]
        secuencias, enlaces = armar(lecturas, 15)
        self.assertEqual(len(secuencias), 5)
        self.assertEqual(len(enlaces), 4)
        # la repeticion queda como un unitig propio
        self.assertIn(repeticion, secuencias)

    def test_minimo_filtra_kmers_unicos(self):
        conteo = contar_kmers(["ACGTACG", "ACGTACG", "GGCCAAT"], 4)
        grafo = construir_grafo(conteo, minimo=2)
        self.assertIn("ACG", grafo)
        self.assertNotIn("GGC", grafo)

    def test_gfa_es_leido_por_load_gfa(self):
        repeticion = secuencia_al_azar(40, 1)
        lecturas = [secuencia_al_azar(60, 2) + repeticion + secuencia_al_azar(60, 4),
                    secuencia_al_azar(60, 3) + repeticion + secuencia_al_azar(60, 5)]
        secuencias, enlaces = armar(lecturas, 15)
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "grafo.gfa"
            escribir_gfa(ruta, secuencias, enlaces, 15)
            grafo = load_gfa(ruta)
        self.assertEqual(len(grafo.segments), len(secuencias))
        self.assertEqual(len(grafo.links), len(enlaces))
        self.assertEqual(grafo.links[0].overlap, "14M")

    def test_leer_lecturas_fasta_y_fastq(self):
        with tempfile.TemporaryDirectory() as carpeta:
            fasta = Path(carpeta) / "a.fa"
            fasta.write_text(">r1\nACGT\nACGT\n>r2\nTTTT\n")
            fastq = Path(carpeta) / "a.fq"
            fastq.write_text("@r1\nACGT\n+\nIIII\n@r2\nTTTT\n+\nIIII\n")
            self.assertEqual(list(leer_lecturas(fasta)), ["ACGTACGT", "TTTT"])
            self.assertEqual(list(leer_lecturas(fastq)), ["ACGT", "TTTT"])


if __name__ == "__main__":
    unittest.main()
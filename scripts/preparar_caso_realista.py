"""Arma un caso (grafo.gfa, lecturas.fa, genoma.fa) a partir de lo que genera simular_lecturas_realistas.py.

El grafo se construye con las lecturas cortas R1 y R2 en ambas hebras. Las
lecturas largas no entran al grafo: se usan después como evidencia
(adaptar_evidencia_sintetica.py --largas).
"""

import argparse
from pathlib import Path
import shutil

from genrl.bruijn.gfa import escribir_gfa
from genrl.bruijn.grafo import compactar_unitigs, construir_grafo, plegar_hebras
from genrl.bruijn.kmers import contar_kmers, leer_lecturas
from genrl.prototypes.synthetic.realistic_reads import escribir_fasta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", required=True, help="Directorio creado por simular_lecturas_realistas.py")
    parser.add_argument("--salida", required=True, help="Directorio nuevo para el caso")
    parser.add_argument("--k", type=int, default=31)
    parser.add_argument("--minimo", type=int, default=3, help="Frecuencia mínima del k-mer")
    args = parser.parse_args()
    if args.k < 2 or args.minimo < 1:
        parser.error("--k debe ser al menos 2 y --minimo al menos 1")

    datos = Path(args.datos)
    salida = Path(args.salida)
    for nombre in ("genoma.fa", "cortas_R1.fastq.gz", "cortas_R2.fastq.gz"):
        if not (datos / nombre).is_file():
            parser.error(f"falta {nombre} en {datos}")
    try:
        salida.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error(f"el directorio de salida ya existe: {salida}; elige uno nuevo")

    lecturas = list(leer_lecturas(datos / "cortas_R1.fastq.gz")) + list(leer_lecturas(datos / "cortas_R2.fastq.gz"))
    conteo = contar_kmers(lecturas, args.k, ambas_hebras=True)
    salidas = construir_grafo(conteo, args.minimo)
    if not salidas:
        parser.error("no quedan k-mers tras el filtro; baja --minimo")
    secuencias, enlaces = plegar_hebras(*compactar_unitigs(salidas, args.k))
    escribir_gfa(salida / "grafo.gfa", secuencias, enlaces, args.k)
    escribir_fasta(salida / "lecturas.fa", [(f"corta{i}", lectura) for i, lectura in enumerate(lecturas)])
    shutil.copy(datos / "genoma.fa", salida / "genoma.fa")
    print(f"unitigs: {len(secuencias)}  enlaces: {len(enlaces)}  lecturas cortas: {len(lecturas)}")
    print(f"caso listo en {salida}")


if __name__ == "__main__":
    main()

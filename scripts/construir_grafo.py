import argparse

from genrl.bruijn.gfa import escribir_gfa
from genrl.bruijn.grafo import compactar_unitigs, construir_grafo
from genrl.bruijn.kmers import contar_kmers, leer_lecturas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lecturas", required=True, help="Archivo FASTA o FASTQ (puede ser .gz)")
    parser.add_argument("--k", type=int, default=31, help="Largo del k-mer")
    parser.add_argument("--minimo", type=int, default=2, help="Frecuencia minima de un k-mer")
    parser.add_argument("--salida", default="outputs/grafo.gfa", help="Archivo GFA de salida")
    argumentos = parser.parse_args()
    if argumentos.minimo < 1:
        parser.error("--minimo debe ser al menos 1")

    conteo = contar_kmers(leer_lecturas(argumentos.lecturas), argumentos.k)
    salidas = construir_grafo(conteo, argumentos.minimo)
    secuencias, enlaces = compactar_unitigs(salidas, argumentos.k)
    escribir_gfa(argumentos.salida, secuencias, enlaces, argumentos.k)

    salientes = {}
    for origen, _ in enlaces:
        salientes[origen] = salientes.get(origen, 0) + 1
    bifurcaciones = sum(1 for cantidad in salientes.values() if cantidad > 1)
    print(f"k-mers distintos: {len(conteo)}")
    print(f"unitigs: {len(secuencias)}  enlaces: {len(enlaces)}  bifurcaciones: {bifurcaciones}")
    print(f"guardado en {argumentos.salida}")


if __name__ == "__main__":
    main()
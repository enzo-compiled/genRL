import argparse

from genrl.bruijn.gfa import escribir_gfa
from genrl.bruijn.grafo import compactar_unitigs, construir_grafo, plegar_hebras
from genrl.bruijn.kmers import contar_kmers, leer_lecturas


def contar_bifurcaciones(enlaces):
    """Cuenta los extremos de unitig desde los que salen dos o más enlaces."""
    salientes = {}
    for enlace in enlaces:
        if len(enlace) == 2:
            origen, destino = enlace
            caminos = [((origen, "+"), (destino, "+"))]
        else:
            origen, o_origen, destino, o_destino = enlace
            inverso = {"+": "-", "-": "+"}
            # un enlace se puede recorrer en los dos sentidos
            caminos = [((origen, o_origen), (destino, o_destino)),
                       ((destino, inverso[o_destino]), (origen, inverso[o_origen]))]
        for desde, hasta in caminos:
            salientes.setdefault(desde, set()).add(hasta)
    return sum(1 for destinos in salientes.values() if len(destinos) > 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lecturas", required=True, nargs="+",
                        help="Uno o más archivos FASTA o FASTQ (pueden ser .gz)")
    parser.add_argument("--k", type=int, default=31, help="Largo del k-mer")
    parser.add_argument("--minimo", type=int, default=2, help="Frecuencia minima de un k-mer")
    parser.add_argument("--ambas-hebras", action="store_true",
                        help="Usar también el complemento inverso de cada lectura")
    parser.add_argument("--salida", default="outputs/grafo.gfa", help="Archivo GFA de salida")
    argumentos = parser.parse_args()
    if argumentos.minimo < 1:
        parser.error("--minimo debe ser al menos 1")

    def todas_las_lecturas():
        for ruta in argumentos.lecturas:
            yield from leer_lecturas(ruta)

    conteo = contar_kmers(todas_las_lecturas(), argumentos.k, argumentos.ambas_hebras)
    salidas = construir_grafo(conteo, argumentos.minimo)
    secuencias, enlaces = compactar_unitigs(salidas, argumentos.k)
    if argumentos.ambas_hebras:
        secuencias, enlaces = plegar_hebras(secuencias, enlaces)
    escribir_gfa(argumentos.salida, secuencias, enlaces, argumentos.k)

    print(f"k-mers distintos: {len(conteo)}")
    print(f"unitigs: {len(secuencias)}  enlaces: {len(enlaces)}  bifurcaciones: {contar_bifurcaciones(enlaces)}")
    print(f"suma de largos de unitigs: {sum(len(s) for s in secuencias)}")
    print(f"guardado en {argumentos.salida}")


if __name__ == "__main__":
    main()
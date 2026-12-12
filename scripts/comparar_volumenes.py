"""Arma un grafo con distintos volumenes de lecturas cortas y compara los resultados.

Usa los datos de simular_lecturas_realistas.py. Cada volumen es un subconjunto
del anterior (los primeros pares de R1 y R2), así que los grafos son comparables.
Se puede comparar un k (--k) o varios (--k-valores) con los mismos volúmenes.
"""

import argparse
import csv
from pathlib import Path
import time
import tracemalloc

from genrl.bruijn.alinear import (alinear_lectura, construir_indice, construir_siguientes,
                                  leer_fasta_con_nombres)
from genrl.bruijn.gfa import escribir_gfa
from genrl.bruijn.grafo import compactar_unitigs, construir_grafo, plegar_hebras
from genrl.bruijn.kmers import complemento_inverso, contar_kmers, leer_lecturas
from genrl.graph.gfa_parser import load_gfa

COLUMNAS = ["k", "lecturas", "cobertura", "kmers_distintos", "kmers_validos", "recuperacion",
            "kmers_falsos", "unitigs", "enlaces", "bifurcaciones", "largo_total",
            "n50_unitigs", "unitig_mayor", "unitigs_falsos", "enlaces_falsos", "tiempo_s",
            "memoria_mb", "largas_alineadas", "largas_cruzan", "largas_cubiertas"]


def kmers_del_genoma(genoma, k):
    """Todos los k-mers del genoma, en las dos hebras."""
    conjunto = set()
    for texto in (genoma, complemento_inverso(genoma)):
        conjunto.update(texto[i:i + k] for i in range(len(texto) - k + 1))
    return conjunto


def construir(lecturas, k, minimo):
    conteo = contar_kmers(lecturas, k, ambas_hebras=True)
    salidas = construir_grafo(conteo, minimo)
    secuencias, enlaces = plegar_hebras(*compactar_unitigs(salidas, k)) if salidas else ([], [])
    return conteo, secuencias, enlaces


def contar_bifurcaciones(enlaces):
    """Extremos de unitig desde los que salen dos o más enlaces."""
    inverso = {"+": "-", "-": "+"}
    salientes = {}
    for origen, o_origen, destino, o_destino in enlaces:
        for desde, hasta in (((origen, o_origen), (destino, o_destino)),
                             ((destino, inverso[o_destino]), (origen, inverso[o_origen]))):
            salientes.setdefault(desde, set()).add(hasta)
    return sum(1 for destinos in salientes.values() if len(destinos) > 1)


def n50(largos):
    total = sum(largos)
    acumulado = 0
    for largo in sorted(largos, reverse=True):
        acumulado += largo
        if acumulado * 2 >= total:
            return largo
    return 0


def metricas(conteo, secuencias, enlaces, genoma, genoma_kmers, k, minimo):
    validos = {kmer for kmer, veces in conteo.items() if veces >= minimo}
    largos = [len(s) for s in secuencias]
    falsos_unitigs = sum(1 for s in secuencias if s not in genoma and complemento_inverso(s) not in genoma)
    # un enlace es real si el k-mer que lo une aparece en el genoma
    falsos_enlaces = 0
    for i, o_i, j, o_j in enlaces:
        derecha = secuencias[j] if o_j == "+" else complemento_inverso(secuencias[j])
        falsos_enlaces += derecha[:k] not in genoma_kmers
    return {
        "kmers_distintos": len(conteo), "kmers_validos": len(validos),
        "recuperacion": len(validos & genoma_kmers) / len(genoma_kmers),
        "kmers_falsos": len(validos - genoma_kmers) / len(validos) if validos else 0.0,
        "unitigs": len(secuencias), "enlaces": len(enlaces),
        "bifurcaciones": contar_bifurcaciones(enlaces), "largo_total": sum(largos),
        "n50_unitigs": n50(largos) if largos else 0, "unitig_mayor": max(largos, default=0),
        "unitigs_falsos": falsos_unitigs, "enlaces_falsos": falsos_enlaces,
    }


def alinear_largas(ruta_gfa, ruta_largas, ka=17):
    grafo = load_gfa(ruta_gfa)
    indice = construir_indice(grafo, ka)
    siguientes = construir_siguientes(grafo)
    alineadas = cruzan = leidas = 0
    cubierto = 0.0
    for nombre, secuencia in leer_fasta_con_nombres(ruta_largas):
        leidas += 1
        alineamiento = alinear_lectura(nombre, secuencia, grafo, indice, siguientes, ka)
        if alineamiento is not None:
            alineadas += 1
            cruzan += len(alineamiento["recorrido"]) >= 2
            cubierto += (alineamiento["fin_lectura"] - alineamiento["inicio_lectura"]) / len(secuencia)
    # cubiertas: porcentaje medio de cada lectura larga que se logra ubicar en el grafo
    return alineadas, cruzan, round(100 * cubierto / leidas, 1) if leidas else 0.0


def dibujar(filas, ruta):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as grafico
    except ImportError:
        print("matplotlib no está instalado: no se dibuja el gráfico")
        return
    paneles = [("unitigs", "Unitigs"), ("enlaces", "Enlaces"), ("recuperacion", "Recuperación de k-mers"),
               ("largo_total", "Largo total de unitigs (pb)"), ("n50_unitigs", "N50 de unitigs (pb)"),
               ("tiempo_s", "Tiempo (s)"), ("memoria_mb", "Memoria máxima (MB)")]
    if any(fila["largas_cubiertas"] != "" for fila in filas):
        paneles[-1] = ("largas_cubiertas", "% de cada larga ubicada en el grafo")
    ks = sorted({fila["k"] for fila in filas})
    columnas = 3
    filas_grafico = (len(paneles) + columnas - 1) // columnas
    figura, ejes = grafico.subplots(filas_grafico, columnas, figsize=(13, 4 * filas_grafico), squeeze=False)
    for eje, (columna, titulo) in zip(ejes.flat, paneles):
        if all(fila[columna] == "" for fila in filas):
            eje.set_visible(False)
            continue
        for k in ks:
            filas_k = [fila for fila in filas if fila["k"] == k]
            x = [fila["lecturas"] for fila in filas_k]
            valores = [fila[columna] for fila in filas_k]
            eje.plot(x, valores, marker="o", label=f"k={k}")
        eje.set_title(titulo)
        eje.set_xlabel("lecturas cortas")
        eje.invert_xaxis()
        if len(ks) > 1:
            eje.legend()
    for eje in ejes.flat[len(paneles):]:
        eje.set_visible(False)
    figura.tight_layout()
    figura.savefig(ruta, dpi=150)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", required=True, help="Directorio creado por simular_lecturas_realistas.py")
    parser.add_argument("--salida", required=True, help="Directorio nuevo para los resultados")
    parser.add_argument("--volumenes", type=int, nargs="+", default=[40000, 30000, 20000, 10000, 5000, 2500],
                        help="Cantidad de lecturas (o de pares, según --unidad) en cada prueba")
    parser.add_argument("--unidad", choices=["lecturas", "pares"], default="lecturas")
    parser.add_argument("--k", type=int, help="Largo de k-mer para una sola prueba (por defecto: 31)")
    parser.add_argument("--k-valores", type=int, nargs="+",
                        help="Largos de k-mer que se compararán con los mismos volúmenes")
    parser.add_argument("--minimo", type=int, default=3)
    parser.add_argument("--largas", help="Lecturas largas FASTA: se alinean a cada grafo")
    parser.add_argument("--medir-memoria", action="store_true",
                        help="Mide la memoria máxima (repite cada construcción, tarda más)")
    args = parser.parse_args()
    if args.k is not None and args.k_valores is not None:
        parser.error("usa --k o --k-valores, no ambos")
    ks = args.k_valores if args.k_valores is not None else [args.k if args.k is not None else 31]
    if (any(k < 2 for k in ks) or len(set(ks)) != len(ks) or args.minimo < 1
            or any(v < 2 for v in args.volumenes)):
        parser.error("--k, --k-valores, --minimo y --volumenes deben ser válidos")

    datos = Path(args.datos)
    for nombre in ("genoma.fa", "cortas_R1.fastq.gz", "cortas_R2.fastq.gz"):
        if not (datos / nombre).is_file():
            parser.error(f"falta {nombre} en {datos}")
    salida = Path(args.salida)
    try:
        salida.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error(f"el directorio de salida ya existe: {salida}; elige uno nuevo")

    genoma = next(leer_fasta_con_nombres(datos / "genoma.fa"))[1]
    r1 = list(leer_lecturas(datos / "cortas_R1.fastq.gz"))
    r2 = list(leer_lecturas(datos / "cortas_R2.fastq.gz"))
    disponibles = len(r1) + len(r2)
    pares_pedidos = [v if args.unidad == "pares" else v // 2 for v in args.volumenes]
    if max(pares_pedidos) > len(r1):
        parser.error(f"hay {len(r1)} pares ({disponibles} lecturas) y se pidió más; "
                     "genera más datos con --cobertura-corta")

    filas = []
    for k in ks:
        genoma_kmers = kmers_del_genoma(genoma, k)
        for pares in pares_pedidos:
            lecturas = r1[:pares] + r2[:pares]
            inicio = time.perf_counter()
            conteo, secuencias, enlaces = construir(lecturas, k, args.minimo)
            tiempo = time.perf_counter() - inicio
            fila = {"k": k, "lecturas": len(lecturas),
                    "cobertura": round(sum(map(len, lecturas)) / len(genoma), 1),
                    "tiempo_s": round(tiempo, 1), "memoria_mb": "", "largas_alineadas": "",
                    "largas_cruzan": "", "largas_cubiertas": ""}
            fila.update(metricas(conteo, secuencias, enlaces, genoma, genoma_kmers, k, args.minimo))
            sufijo_k = f"_k{k}" if len(ks) > 1 else ""
            ruta_gfa = salida / f"grafo_{len(lecturas)}{sufijo_k}.gfa"
            escribir_gfa(ruta_gfa, secuencias, enlaces, k)
            if args.medir_memoria:
                del conteo
                tracemalloc.start()
                construir(lecturas, k, args.minimo)
                fila["memoria_mb"] = round(tracemalloc.get_traced_memory()[1] / 1e6, 1)
                tracemalloc.stop()
            if args.largas and secuencias:  # con un grafo vacío no hay dónde alinear
                alineadas, cruzan, cubiertas = alinear_largas(ruta_gfa, args.largas)
                fila.update(largas_alineadas=alineadas, largas_cruzan=cruzan, largas_cubiertas=cubiertas)
            for columna in ("recuperacion", "kmers_falsos"):
                fila[columna] = round(fila[columna], 4)
            filas.append(fila)
            print(f"listo: k={k}, {len(lecturas)} lecturas ({fila['cobertura']}x) "
                  f"-> {fila['unitigs']} unitigs, {fila['largo_total']} pb", flush=True)

    with open(salida / "resumen.csv", "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS)
        escritor.writeheader()
        escritor.writerows(filas)
    dibujar(filas, salida / "comparacion_volumenes.png")
    print()
    print("  ".join(f"{columna[:11]:>11}" for columna in COLUMNAS))
    for fila in filas:
        print("  ".join(f"{str(fila[columna]):>11}" for columna in COLUMNAS))
    print(f"\nresultados en {salida}")


if __name__ == "__main__":
    main()

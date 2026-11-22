"""Dibuja un grafo GFA (unitigs y enlaces) y lo guarda como imagen PNG."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  
import matplotlib.pyplot as grafico
import networkx as nx

from genrl.graph.gfa_parser import load_gfa

MAXIMO_NODOS = 300


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gfa", required=True, help="Archivo GFA a dibujar")
    parser.add_argument("--salida", default="data/processed/grafo.png", help="Imagen PNG de salida")
    parser.add_argument("--forzar", action="store_true", help="Dibujar aunque tenga muchos nodos")
    argumentos = parser.parse_args()

    grafo_gfa = load_gfa(argumentos.gfa)
    if len(grafo_gfa.segments) > MAXIMO_NODOS and not argumentos.forzar:
        parser.error(f"el grafo tiene {len(grafo_gfa.segments)} nodos (más de {MAXIMO_NODOS}); usa --forzar")

    grafo = nx.DiGraph()
    for nombre, segmento in grafo_gfa.segments.items():
        largo = segmento.length if segmento.length is not None else 0
        grafo.add_node(nombre, largo=largo)
    for enlace in grafo_gfa.links:
        grafo.add_edge(enlace.source, enlace.target)

    posiciones = nx.spring_layout(grafo, seed=1, k=1.5)
    colores = []
    tamanos = []
    for nodo in grafo.nodes:
        es_bifurcacion = grafo.out_degree(nodo) > 1 or grafo.in_degree(nodo) > 1
        colores.append("#e8826b" if es_bifurcacion else "#7ab0d4")
        tamanos.append(500 + 12 * grafo.nodes[nodo]["largo"] ** 0.5)
    etiquetas = {nodo: f"{nodo}\n{grafo.nodes[nodo]['largo']} pb" for nodo in grafo.nodes}

    grafico.figure(figsize=(11, 8))
    nx.draw_networkx_edges(grafo, posiciones, arrows=True, arrowsize=18,
                           node_size=tamanos, edge_color="#555555", connectionstyle="arc3,rad=0.1")
    nx.draw_networkx_nodes(grafo, posiciones, node_color=colores, node_size=tamanos)
    nx.draw_networkx_labels(grafo, posiciones, labels=etiquetas, font_size=7)
    grafico.title(f"Grafo de De Bruijn compactado: {grafo.number_of_nodes()} unitigs, "
                  f"{grafo.number_of_edges()} enlaces (rojo = bifurcación)")
    grafico.axis("off")
    Path(argumentos.salida).parent.mkdir(parents=True, exist_ok=True)
    grafico.savefig(argumentos.salida, dpi=150, bbox_inches="tight")
    print(f"imagen guardada en {argumentos.salida}")


if __name__ == "__main__":
    main()
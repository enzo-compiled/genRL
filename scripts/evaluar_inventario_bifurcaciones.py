"""Contrasta el inventario de bifurcaciones con un grafo orientado NetworkX."""

import argparse
import json
from pathlib import Path
import sys

import networkx as nx

from genrl.graph.branch_inventory import inventory_branches
from genrl.graph.gfa_parser import load_gfa


def evaluate(graph):
    oriented = nx.DiGraph()
    oriented.add_nodes_from((name, strand) for name in graph.segments for strand in ("+", "-"))
    for link in graph.links:
        oriented.add_edge((link.source, link.source_orientation), (link.target, link.target_orientation))
        oriented.add_edge((link.target, "+" if link.target_orientation == "-" else "-"),
                          (link.source, "+" if link.source_orientation == "-" else "-"))
    expected = {node for node in oriented if oriented.out_degree(node) >= 2}
    branches = inventory_branches(graph)
    observed = {(row["segmento"], row["orientacion"]) for row in branches}
    missing, extra = sorted(expected - observed), sorted(observed - expected)
    mismatches = []
    for branch in branches:
        node = (branch["segmento"], branch["orientacion"])
        entries = {(n["segmento"], n["orientacion"]) for n in branch["entradas"]}
        exits = {(n["segmento"], n["orientacion"]) for n in branch["salidas"]}
        next_count = sum(oriented.out_degree(n) >= 2 for n in oriented.successors(node))
        if (entries != set(oriented.predecessors(node))
                or exits != set(oriented.successors(node))
                or len(entries) != branch["numero_entradas"]
                or len(exits) != branch["numero_salidas"]
                or branch["salidas_que_vuelven_a_bifurcarse"] != next_count):
            mismatches.append({"segmento": node[0], "orientacion": node[1]})
    return {
        "metodo_referencia": "NetworkX: grado saliente orientado con enlaces inversos",
        "esperadas": len(expected), "detectadas": len(observed),
        "coincidentes": len(expected & observed),
        "faltantes": [list(node) for node in missing],
        "adicionales": [list(node) for node in extra],
        "registros_duplicados": len(branches) - len(observed),
        "vecindades_discrepantes": mismatches,
        "precision_topologica": len(expected & observed) / len(observed) if observed else None,
        "exhaustividad_topologica": len(expected & observed) / len(expected) if expected else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gfa", help="Archivo GFA a contrastar")
    parser.add_argument("--salida", help="Archivo JSON nuevo; por defecto se escribe en stdout")
    args = parser.parse_args()
    try:
        graph = load_gfa(args.gfa)
        report = {"grafo": str(Path(args.gfa)), **evaluate(graph)}
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.salida:
            with Path(args.salida).open("x", encoding="utf-8") as output:
                output.write(text)
            print(f"Esperadas: {report['esperadas']}; detectadas: {report['detectadas']}; "
                  f"faltantes: {len(report['faltantes'])}; adicionales: {len(report['adicionales'])}; "
                  f"vecindades discrepantes: {len(report['vecindades_discrepantes'])}; "
                  f"informe: {args.salida}", file=sys.stderr)
        else:
            print(text, end="")
        if (report["faltantes"] or report["adicionales"] or report["registros_duplicados"]
                or report["vecindades_discrepantes"]):
            return 1
        return 0
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())

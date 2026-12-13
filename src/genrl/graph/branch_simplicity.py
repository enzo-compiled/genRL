"""Referencia topológica provisional para agrupar bifurcaciones."""

from collections import defaultdict

from genrl.graph.branch_inventory import inventory_branches
from genrl.graph.gfa_parser import Graph


def group_by_simplicity(graph: Graph):
    groups = defaultdict(list)
    unknown = []
    for branch in inventory_branches(graph):
        if branch["numero_entradas"] == 0:
            unknown.append(branch)
        else:
            score = branch["numero_entradas"] * branch["numero_salidas"]
            groups[score].append(branch)
    return {
        "grupos": [
            {"producto": score, "cantidad": len(groups[score]), "bifurcaciones": groups[score]}
            for score in sorted(groups)
        ],
        "sin_puntuacion": unknown,
        "cantidad_sin_puntuacion": len(unknown),
    }

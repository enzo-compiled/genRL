"""Inventario topológico de bifurcaciones orientadas de un grafo GFA."""

from collections import defaultdict

from genrl.graph.gfa_parser import Graph


def _reverse(node):
    name, orientation = node
    return name, "-" if orientation == "+" else "+"


def inventory_branches(graph: Graph):
    """Cuenta destinos distintos, incluyendo el recorrido inverso de cada enlace."""
    outgoing = defaultdict(set)
    incoming = defaultdict(set)
    for link in graph.links:
        source = (link.source, link.source_orientation)
        target = (link.target, link.target_orientation)
        for start, end in ((source, target), (_reverse(target), _reverse(source))):
            outgoing[start].add(end)
            incoming[end].add(start)

    def describe(node):
        name, orientation = node
        return {
            "segmento": name,
            "orientacion": orientation,
            "longitud_pb": graph.segments[name].length,
        }

    branches = []
    for node in sorted(outgoing):
        successors = sorted(outgoing[node])
        if len(successors) < 2:
            continue
        predecessors = sorted(incoming[node])
        next_branch_count = sum(len(outgoing[successor]) > 1 for successor in successors)
        branches.append({
            **describe(node),
            "numero_entradas": len(predecessors),
            "numero_salidas": len(successors),
            "entradas": [describe(item) for item in predecessors],
            "salidas": [describe(item) for item in successors],
            "salidas_que_vuelven_a_bifurcarse": next_branch_count,
            "clasificacion": "no_clasificada",
        })
    return branches

"""Métricas sobre enlaces propuestos, sin modificar el grafo base."""

import re

from genrl.graph.evidence_case import _link_for
from genrl.reference.verifier import ContinuityResult, Occurrence, SelectedPath, continuity_metrics


def graph_continuity(graph, joins):
    successors = {}
    predecessors = {}
    orientations = {}
    overlaps = {}
    for candidate in joins:
        left, right = candidate.left, candidate.right
        if (left.segment == right.segment or left.segment in successors or right.segment in predecessors
                or (left.segment in orientations and orientations[left.segment] != left.orientation)
                or (right.segment in orientations and orientations[right.segment] != right.orientation)):
            return ContinuityResult("indeterminada", None, (), "enlaces ramificados o con orientación incompatible")
        orientations[left.segment], orientations[right.segment] = left.orientation, right.orientation
        successors[left.segment], predecessors[right.segment] = right.segment, left.segment
        cigar = _link_for(graph, candidate).overlap
        match = re.fullmatch(r"([0-9]+)M", cigar)
        overlaps[(left.segment, right.segment)] = int(match.group(1)) if match else None
    paths = []
    visited = set()
    for start in graph.segments:
        if start in predecessors:
            continue
        current = start
        occurrences = []
        path_overlaps = []
        while current is not None:
            if current in visited:
                return ContinuityResult("indeterminada", None, (), "ciclo o segmento compartido")
            visited.add(current)
            occurrences.append(Occurrence(current, graph.segments[current].length))
            next_segment = successors.get(current)
            if next_segment is not None:
                path_overlaps.append(overlaps[(current, next_segment)])
            current = next_segment
        paths.append(SelectedPath(tuple(occurrences), tuple(path_overlaps)))
    if len(visited) != len(graph.segments):
        return ContinuityResult("indeterminada", None, (), "ciclo")
    return continuity_metrics(paths)

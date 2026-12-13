"""Validación de recorridos GAF sobre enlaces orientados del GFA."""

import re


_INDICES_ENLACES = {}


def _indice_enlaces(graph):
    guardado = _INDICES_ENLACES.get(id(graph))
    if guardado is None or guardado[0] is not graph:
        indice = {}
        for link in graph.links:
            clave = (link.source, link.source_orientation, link.target, link.target_orientation)
            indice.setdefault(clave, []).append(link)
        guardado = (graph, indice)
        _INDICES_ENLACES[id(graph)] = guardado
    return guardado[1]


def validate_walk(graph, alignment):
    """Rechaza recorridos cuya longitud o enlaces no puedan verificarse."""
    segments = alignment.path
    lengths = [graph.segments[name].length for name, _ in segments]
    if any(length is None for length in lengths):
        raise ValueError(f"Longitud desconocida en recorrido de {alignment.query}")
    overlap_sum = 0
    indice = _indice_enlaces(graph)
    for (left, lo), (right, ro) in zip(segments, segments[1:]):
        reverse = {"+": "-", "-": "+"}
        keys = {(left, lo, right, ro), (right, reverse[ro], left, reverse[lo])}
        matches = [link for key in keys for link in indice.get(key, [])]
        if len(matches) != 1:
            raise ValueError(f"Se necesita exactamente un enlace GFA para {left}{lo} -> {right}{ro}")
        match = re.fullmatch(r"([0-9]+)M", matches[0].overlap)
        if match is None:
            raise ValueError(f"Solapamiento no verificable en recorrido de {alignment.query}")
        overlap = int(match.group(1))
        if overlap > min(graph.segments[left].length, graph.segments[right].length):
            raise ValueError(f"Solapamiento inválido en recorrido de {alignment.query}")
        overlap_sum += overlap
    if sum(lengths) - overlap_sum != alignment.path_length:
        raise ValueError(f"Longitud GAF inconsistente para {alignment.query}")

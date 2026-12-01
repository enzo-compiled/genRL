"""Adaptador explícito de subgrafos para experimentos no destructivos."""

from dataclasses import dataclass
import math
import re
from types import MappingProxyType
from typing import Mapping, Tuple

from genrl.graph.alignment_parser import load_gaf
from genrl.graph.gfa_parser import Graph, load_gfa
from genrl.graph.hic import load_contacts
from genrl.reference.fasta import load_fasta
from genrl.reference.verifier import OrientedSegment, Placement


@dataclass(frozen=True)
class Candidate:
    left: OrientedSegment
    right: OrientedSegment


@dataclass(frozen=True)
class ZoneSpec:
    id: str
    repeat_segment: str
    candidates: Tuple[Candidate, ...]


@dataclass(frozen=True)
class EvidenceCase:
    graph: Graph
    zones: tuple
    reference: Mapping[str, str]
    placements: Mapping[str, Tuple[Placement, ...]]
    max_gap: int
    max_overlap: int
    join_overlap_mode: str = "tolerant"


def _reverse(segment):
    return OrientedSegment(segment.segment, "-" if segment.orientation == "+" else "+")


_INDICES_ENLACES = {}


def _indice_enlaces(graph):
    """Índice (origen, orientación, destino, orientación) -> enlaces; se arma una vez por grafo."""
    guardado = _INDICES_ENLACES.get(id(graph))
    if guardado is None or guardado[0] is not graph:
        indice = {}
        for link in graph.links:
            clave = (link.source, link.source_orientation, link.target, link.target_orientation)
            indice.setdefault(clave, []).append(link)
        guardado = (graph, indice)
        _INDICES_ENLACES[id(graph)] = guardado
    return guardado[1]


def _link_for(graph, candidate):
    indice = _indice_enlaces(graph)
    claves = {
        (candidate.left.segment, candidate.left.orientation, candidate.right.segment, candidate.right.orientation),
        (candidate.right.segment, _reverse(candidate.right).orientation,
         candidate.left.segment, _reverse(candidate.left).orientation),
    }
    matches = [link for clave in claves for link in indice.get(clave, [])]
    if len(matches) != 1:
        raise ValueError(f"Se necesita exactamente un enlace GFA para {candidate}")
    return matches[0]


def _counts(alignments, candidates, graph, support_mode, min_flank=0):
    """Cuenta lecturas que identifican una sola alternativa en la zona.

    El modo spanning acepta alineamientos aproximados (por ejemplo, lecturas
    largas con inserciones y deleciones): la lectura debe cruzar el enlace y
    extenderse al menos min_flank bases hacia cada lado.
    """
    support = [set() for _ in candidates]
    by_query = {}
    for alignment in alignments:
        by_query.setdefault(alignment.query, []).append(alignment)
    for query, records in by_query.items():
        if len(records) != 1:
            continue
        alignment = records[0]
        if alignment.mapping_quality in (0, 255):
            continue
        if support_mode == "partial" and not (
                alignment.matches == alignment.block_length
                == alignment.query_end - alignment.query_start
                == alignment.path_end - alignment.path_start):
            continue
        walk = alignment.path
        covered = set()
        if support_mode in ("partial", "spanning"):
            offset = 0
            for j in range(len(walk) - 1):
                left, right = walk[j], walk[j + 1]
                candidate = Candidate(OrientedSegment(*left), OrientedSegment(*right))
                link = _link_for(graph, candidate)
                match = re.fullmatch(r"([0-9]+)M", link.overlap)
                if match is None or graph.segments[left[0]].length is None:
                    raise ValueError("Recorrido sin solapamiento o longitud verificable")
                overlap = int(match.group(1))
                end = offset + graph.segments[left[0]].length
                if support_mode == "partial":
                    crosses = alignment.path_start < end - overlap and alignment.path_end > end
                else:
                    crosses = (alignment.path_start <= end - overlap - min_flank
                               and alignment.path_end >= end + min_flank)
                if crosses:
                    covered.add(j)
                offset = end - overlap
        if support_mode == "complete" and (
                alignment.path_start != 0 or alignment.path_end != alignment.path_length):
            continue
        matched = set()
        for i, candidate in enumerate(candidates):
            forms = [((candidate.left.segment, candidate.left.orientation),
                      (candidate.right.segment, candidate.right.orientation))]
            if support_mode == "spanning":  # el mismo enlace recorrido en sentido contrario
                forms.append(((candidate.right.segment, _reverse(candidate.right).orientation),
                              (candidate.left.segment, _reverse(candidate.left).orientation)))
            if any(walk[j:j + 2] in forms and (support_mode == "complete" or j in covered)
                   for j in range(len(walk) - 1)):
                matched.add(i)
        if len(matched) == 1:
            support[next(iter(matched))].add(query)
    return tuple(len(reads) for reads in support)


def _validate_walk(graph, alignment):
    """Rechaza recorridos cuya longitud o enlaces no puedan verificarse."""
    segments = alignment.path
    lengths = [graph.segments[name].length for name, _ in segments]
    if any(length is None for length in lengths):
        raise ValueError(f"Longitud desconocida en recorrido de {alignment.query}")
    overlap_sum = 0
    for (left, lo), (right, ro) in zip(segments, segments[1:]):
        link = _link_for(graph, Candidate(OrientedSegment(left, lo), OrientedSegment(right, ro)))
        match = re.fullmatch(r"([0-9]+)M", link.overlap)
        if match is None:
            raise ValueError(f"Solapamiento no verificable en recorrido de {alignment.query}")
        overlap = int(match.group(1))
        if overlap > min(graph.segments[left].length, graph.segments[right].length):
            raise ValueError(f"Solapamiento inválido en recorrido de {alignment.query}")
        overlap_sum += overlap
    if sum(lengths) - overlap_sum != alignment.path_length:
        raise ValueError(f"Longitud GAF inconsistente para {alignment.query}")


def load_evidence_case(*, gfa_path, gaf_path, zones, coverage, unique_coverage,
                       ont_n50, reference_path, placements, max_gap, max_overlap,
                       hic_path=None, hic_scale=None, support_mode="complete", join_overlap_mode="tolerant",
                       min_flank=20):
    """Carga entradas explícitas sin modificar archivos ni inferir verdad."""
    if not math.isfinite(unique_coverage) or unique_coverage <= 0 or not math.isfinite(ont_n50) or ont_n50 <= 0:
        raise ValueError("unique_coverage y ont_n50 deben ser positivos y finitos")
    if isinstance(max_gap, bool) or not isinstance(max_gap, int) or max_gap < 0 or isinstance(max_overlap, bool) or not isinstance(max_overlap, int) or max_overlap < 0:
        raise ValueError("max_gap y max_overlap deben ser enteros no negativos")
    if support_mode not in ("complete", "partial", "spanning"):
        raise ValueError("support_mode debe ser complete, partial o spanning")
    if isinstance(min_flank, bool) or not isinstance(min_flank, int) or min_flank < 0:
        raise ValueError("min_flank debe ser un entero no negativo")
    if join_overlap_mode not in ("tolerant", "exact"):
        raise ValueError("join_overlap_mode debe ser tolerant o exact")
    graph = load_gfa(gfa_path)
    alignments = load_gaf(gaf_path, graph)
    for alignment in alignments:
        _validate_walk(graph, alignment)
    reference = load_fasta(reference_path)
    if (hic_path is None) != (hic_scale is None):
        raise ValueError("hic_path y hic_scale deben proporcionarse juntos")
    contacts = load_contacts(hic_path, scale=hic_scale) if hic_path is not None else None
    zone_ids = set()
    result = []
    for zone in zones:
        if not zone.id or zone.id in zone_ids or zone.repeat_segment not in graph.segments or len(zone.candidates) < 2:
            raise ValueError("Zona inválida, duplicada o con menos de dos candidatos")
        zone_ids.add(zone.id)
        if len(set(zone.candidates)) != len(zone.candidates):
            raise ValueError(f"Candidatos duplicados en {zone.id}")
        segment = graph.segments[zone.repeat_segment]
        if segment.length is None or zone.repeat_segment not in coverage:
            raise ValueError(f"Falta longitud o cobertura para {zone.repeat_segment}")
        cov = coverage[zone.repeat_segment]
        if not math.isfinite(cov) or cov < 0:
            raise ValueError("Cobertura inválida")
        for candidate in zone.candidates:
            if candidate.left.orientation not in ("+", "-") or candidate.right.orientation not in ("+", "-"):
                raise ValueError("Orientación inválida")
            link = _link_for(graph, candidate)
            if join_overlap_mode == "exact" and re.fullmatch(r"[0-9]+M", link.overlap) is None:
                raise ValueError("El modo exact requiere solapamientos nM")
        counts = _counts(alignments, zone.candidates, graph, support_mode, min_flank)
        hic_signals = [contacts.support(c.left.segment, c.right.segment) for c in zone.candidates] if contacts else []
        hic_available = bool(hic_signals) and all(signal.has_hic for signal in hic_signals)
        order = sorted(range(len(counts)), key=lambda i: (-counts[i], i))
        best, second = counts[order[0]], counts[order[1]]
        margin = (best - second) / best if best else 0.0
        hic_scores = [s.value for s in hic_signals] if hic_available else [0.0] * len(counts)
        hic_sorted = sorted(hic_scores, reverse=True)
        hic_margin = ((hic_sorted[0] - hic_sorted[1]) / hic_sorted[0]) if hic_available and hic_sorted[0] else 0.0
        degree = sum(link.source == zone.repeat_segment for link in graph.links) + sum(link.target == zone.repeat_segment for link in graph.links)
        features = (min(cov / unique_coverage, 10.0) / 10.0,
                    min(segment.length / ont_n50, 5.0) / 5.0,
                    math.tanh(best / unique_coverage), margin,
                    min(degree / 10.0, 1.0), hic_margin, float(hic_available))
        selected = min(range(len(counts)), key=lambda i: (-counts[i], -hic_scores[i], i))
        result.append((zone.id, features, 1.0 - margin, zone.candidates[selected]))
    if not result:
        raise ValueError("El caso debe contener zonas")
    copied_placements = {name: tuple(items) for name, items in placements.items()}
    return EvidenceCase(graph, tuple(result), reference, MappingProxyType(copied_placements),
                        max_gap, max_overlap, join_overlap_mode)

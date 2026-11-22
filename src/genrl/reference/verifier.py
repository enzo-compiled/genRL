"""Verificación conservadora de uniones y continuidad sobre datos explícitos."""

from dataclasses import dataclass
from typing import Mapping, Optional, Sequence, Tuple


@dataclass(frozen=True)
class Placement:
    reference: str
    start: int
    end: int
    orientation: str


@dataclass(frozen=True)
class OrientedSegment:
    segment: str
    orientation: str


@dataclass(frozen=True)
class JoinResult:
    status: str
    reason: str


def check_join(left: OrientedSegment, right: OrientedSegment, *,
               placements: Mapping[str, Sequence[Placement]],
               reference: Mapping[str, str], max_gap: int, max_overlap: int,
               expected_overlap: Optional[int] = None):
    """Evalúa uniones solo con una ubicación completa y fiable por segmento."""
    if (isinstance(max_gap, bool) or not isinstance(max_gap, int) or max_gap < 0
            or isinstance(max_overlap, bool) or not isinstance(max_overlap, int) or max_overlap < 0):
        raise ValueError("max_gap y max_overlap deben ser enteros no negativos")
    if expected_overlap is not None and (
            isinstance(expected_overlap, bool) or not isinstance(expected_overlap, int) or expected_overlap < 0):
        raise ValueError("expected_overlap debe ser un entero no negativo o None")
    if not left.segment or not right.segment or left.orientation not in ("+", "-") or right.orientation not in ("+", "-"):
        raise ValueError("segmento u orientación inválidos")
    for segment in (left.segment, right.segment):
        for placement in placements.get(segment, ()):
            if (placement.reference not in reference or placement.orientation not in ("+", "-")
                    or isinstance(placement.start, bool) or not isinstance(placement.start, int)
                    or isinstance(placement.end, bool) or not isinstance(placement.end, int)
                    or not 0 <= placement.start < placement.end <= len(reference[placement.reference])):
                raise ValueError(f"ubicación inválida para {segment}")
    a = placements.get(left.segment, ())
    b = placements.get(right.segment, ())
    if left.segment == right.segment or len(a) != 1 or len(b) != 1:
        return JoinResult("indeterminada", "ubicaciones ausentes, múltiples o segmento repetido")
    first, second = a[0], b[0]
    if first.reference != second.reference:
        return JoinResult("incompatible", "referencias distintas")
    direction_a = first.orientation == left.orientation
    direction_b = second.orientation == right.orientation
    if direction_a != direction_b:
        return JoinResult("incompatible", "orientaciones incompatibles")
    if direction_a and (first.start > second.start or first.end > second.end):
        return JoinResult("incompatible", "orden o contención incompatible")
    if not direction_a and (second.start > first.start or second.end > first.end):
        return JoinResult("incompatible", "orden o contención incompatible")
    gap = second.start - first.end if direction_a else first.start - second.end
    if -max_overlap <= gap <= max_gap:
        if expected_overlap is not None and gap != -expected_overlap:
            return JoinResult("incompatible", "solapamiento distinto del enlace")
        return JoinResult("compatible", "distancia y orientación compatibles")
    return JoinResult("incompatible", "distancia o orden incompatibles")


@dataclass(frozen=True)
class Occurrence:
    occurrence_id: str
    length: Optional[int]


@dataclass(frozen=True)
class SelectedPath:
    occurrences: Tuple[Occurrence, ...]
    overlaps: Tuple[Optional[int], ...]


@dataclass(frozen=True)
class ContinuityResult:
    status: str
    n50: Optional[int]
    path_lengths: Tuple[int, ...]
    reason: str


def continuity_metrics(paths: Sequence[SelectedPath]):
    """N50 para ocurrencias únicas; devuelve indeterminada ante datos incompletos."""
    seen = set()
    lengths = []
    if not paths:
        return ContinuityResult("indeterminada", None, (), "sin caminos")
    for path in paths:
        if not path.occurrences or len(path.overlaps) != len(path.occurrences) - 1:
            raise ValueError("camino vacío o cantidad incorrecta de solapamientos")
        for occurrence in path.occurrences:
            if not occurrence.occurrence_id:
                raise ValueError("identificador de ocurrencia vacío")
            if occurrence.occurrence_id in seen:
                return ContinuityResult("indeterminada", None, (), "ocurrencia repetida o compartida")
            seen.add(occurrence.occurrence_id)
            if occurrence.length is None:
                return ContinuityResult("indeterminada", None, (), "longitud desconocida")
            if isinstance(occurrence.length, bool) or not isinstance(occurrence.length, int) or occurrence.length <= 0:
                raise ValueError("longitud inválida")
        if any(overlap is None for overlap in path.overlaps):
            return ContinuityResult("indeterminada", None, (), "solapamiento desconocido")
        for i, overlap in enumerate(path.overlaps):
            if (isinstance(overlap, bool) or not isinstance(overlap, int) or overlap < 0
                    or overlap > min(path.occurrences[i].length, path.occurrences[i + 1].length)):
                raise ValueError("solapamiento inválido")
        for i in range(1, len(path.occurrences) - 1):
            if path.overlaps[i - 1] + path.overlaps[i] > path.occurrences[i].length:
                return ContinuityResult("indeterminada", None, (), "solapamientos internos superpuestos")
        lengths.append(sum(o.length for o in path.occurrences) - sum(path.overlaps))
    ordered = sorted(lengths, reverse=True)
    total = sum(ordered)
    cumulative = 0
    for length in ordered:
        cumulative += length
        if 2 * cumulative >= total:
            return ContinuityResult("calculada", length, tuple(lengths), "longitudes de caminos seleccionados")
    raise ValueError("No hay longitud para calcular N50")

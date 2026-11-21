"""Lector de GAF con recorridos explícitos y doce campos obligatorios."""

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Tuple

from genrl.graph.gfa_parser import Graph, valid_name


@dataclass(frozen=True)
class Alignment:
    query: str
    query_length: int
    query_start: int
    query_end: int
    strand: str
    path: Tuple[Tuple[str, str], ...]
    path_length: int
    path_start: int
    path_end: int
    matches: int
    block_length: int
    mapping_quality: int


def load_gaf(path, graph: Graph):
    """Acepta recorridos >id<id, sin subrangos ni etiquetas opcionales."""
    alignments = []
    with Path(path).open(encoding="ascii") as handle:
        for line_number, raw in enumerate(handle, 1):
            fields = raw.rstrip("\r\n").split("\t")
            try:
                if len(fields) != 12 or not valid_name(fields[0]):
                    raise ValueError("se requieren exactamente 12 campos GAF")
                if fields[4] not in ("+", "-"):
                    raise ValueError("strand inválido")
                walk = re.findall(r"([><])([^><\s:]+)", fields[5])
                if not walk or "".join(direction + name for direction, name in walk) != fields[5]:
                    raise ValueError("recorrido GAF no admitido")
                if any(name not in graph.segments for _, name in walk):
                    raise ValueError("recorrido con segmento inexistente")
                indices = (1, 2, 3, 6, 7, 8, 9, 10, 11)
                if any(not re.fullmatch(r"[0-9]+", fields[i]) for i in indices):
                    raise ValueError("campo numérico GAF inválido")
                numbers = [int(fields[i]) for i in indices]
                qlen, qstart, qend, plen, pstart, pend, matches, block, mapq = numbers
                if not (0 <= qstart < qend <= qlen and 0 <= pstart < pend <= plen
                        and 0 <= matches <= block and block > 0 and 0 <= mapq <= 255):
                    raise ValueError("coordenadas o valores GAF inválidos")
                alignments.append(Alignment(fields[0], qlen, qstart, qend, fields[4],
                                            tuple((name, "+" if direction == ">" else "-") for direction, name in walk),
                                            plen, pstart, pend, matches, block, mapq))
            except ValueError as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return tuple(alignments)

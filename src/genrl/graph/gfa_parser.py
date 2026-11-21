"""Lector acotado GFA1: segmentos S y enlaces L; no modifica el archivo."""

from dataclasses import dataclass
from pathlib import Path
import re
from types import MappingProxyType
from typing import Mapping, Optional, Tuple


@dataclass(frozen=True)
class Segment:
    name: str
    sequence: Optional[str]
    length: Optional[int]


@dataclass(frozen=True)
class Link:
    source: str
    source_orientation: str
    target: str
    target_orientation: str
    overlap: str


@dataclass(frozen=True)
class Graph:
    segments: Mapping[str, Segment]
    links: Tuple[Link, ...]


def valid_name(value):
    return bool(value) and value[0] not in "*=" and all(33 <= ord(c) <= 126 for c in value) and "+," not in value and "-," not in value


def load_gfa(path):
    """Acepta H, S, L, comentarios y etiqueta LN:i; rechaza otros registros/tags."""
    segments = {}
    links = []
    with Path(path).open(encoding="ascii") as handle:
        for line_number, raw in enumerate(handle, 1):
            line = raw.rstrip("\r\n")
            if line.startswith("#"):
                continue
            fields = line.split("\t")
            try:
                if fields[0] == "H":
                    if fields[1:] not in ([], ["VN:Z:1.0"], ["VN:Z:1.1"], ["VN:Z:1.2"]):
                        raise ValueError("cabecera no admitida")
                elif fields[0] == "S":
                    if len(fields) not in (3, 4) or not valid_name(fields[1]) or fields[1] in segments:
                        raise ValueError("segmento inválido o duplicado")
                    seq = fields[2]
                    if seq != "*" and not re.fullmatch(r"[A-Za-z=.]+", seq):
                        raise ValueError("secuencia de segmento inválida")
                    length = None if seq == "*" else len(seq)
                    if len(fields) == 4:
                        if not re.fullmatch(r"LN:i:[0-9]+", fields[3]):
                            raise ValueError("etiqueta de segmento no admitida")
                        tag_length = int(fields[3][5:])
                        if tag_length <= 0 or (length is not None and tag_length != length):
                            raise ValueError("longitud LN inválida")
                        length = tag_length
                    segments[fields[1]] = Segment(fields[1], None if seq == "*" else seq, length)
                elif fields[0] == "L":
                    if len(fields) != 6 or not valid_name(fields[1]) or not valid_name(fields[3]):
                        raise ValueError("enlace inválido o etiquetas no admitidas")
                    if fields[2] not in ("+", "-") or fields[4] not in ("+", "-"):
                        raise ValueError("orientación inválida")
                    if fields[5] != "*" and not re.fullmatch(r"(?:[0-9]+[MIDNSHP=X])+", fields[5]):
                        raise ValueError("CIGAR inválido")
                    links.append(Link(*fields[1:]))
                else:
                    raise ValueError(f"registro no admitido: {fields[0]!r}")
            except ValueError as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
    for link in links:
        if link.source not in segments or link.target not in segments:
            raise ValueError(f"{path}: enlace con segmento inexistente: {link}")
    return Graph(MappingProxyType(segments), tuple(links))

"""Contactos Hi-C no dirigidos, con disponibilidad explícita."""

import csv
from dataclasses import dataclass
import math
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, Tuple


@dataclass(frozen=True)
class ContactSignal:
    value: float
    has_hic: float


@dataclass(frozen=True)
class Contacts:
    counts: Mapping[Tuple[str, str], float]
    scale: float

    def support(self, node_a, node_b):
        key = tuple(sorted((node_a, node_b)))
        if key not in self.counts:
            return ContactSignal(0.0, 0.0)
        return ContactSignal(min(self.counts[key] / self.scale, 1.0), 1.0)


def load_contacts(path, *, scale, delimiter="\t"):
    """Normaliza min(contacts / scale, 1); escala positiva explícita."""
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("scale debe ser finita y positiva")
    counts = {}
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle, delimiter=delimiter, strict=True)
        if next(reader, None) != ["node_a", "node_b", "contacts"]:
            raise ValueError(f"{path}: cabecera Hi-C inválida")
        for fields in reader:
            try:
                if len(fields) != 3 or not fields[0].strip() or not fields[1].strip():
                    raise ValueError("fila Hi-C inválida")
                if fields[0] != fields[0].strip() or fields[1] != fields[1].strip():
                    raise ValueError("identificador con espacios")
                count = float(fields[2])
                if not math.isfinite(count) or count < 0:
                    raise ValueError("contactos deben ser finitos y no negativos")
                key = tuple(sorted(fields[:2]))
                if key in counts:
                    raise ValueError("par de nodos duplicado")
                counts[key] = count
            except ValueError as exc:
                raise ValueError(f"{path}:{reader.line_num}: {exc}") from exc
    return Contacts(MappingProxyType(counts), float(scale))

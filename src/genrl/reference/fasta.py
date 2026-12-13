"""Lector de referencia FASTA para archivos pequeños."""

import re
from types import MappingProxyType

from genrl.bruijn.kmers import abrir_archivo

def load_fasta(path):
    """Devuelve secuencias por primer token del encabezado, en mayúsculas."""
    sequences = {}
    name = None
    with abrir_archivo(path) as handle:
        for line_number, raw in enumerate(handle, 1):
            line = raw.strip()
            if line.startswith(">"):
                if name is not None and not sequences[name]:
                    raise ValueError(f"{path}:{line_number}: secuencia vacía")
                tokens = line[1:].split()
                if not tokens or tokens[0] in sequences:
                    raise ValueError(f"{path}:{line_number}: identificador vacío o duplicado")
                name = tokens[0]
                sequences[name] = []
            else:
                if name is None or not re.fullmatch(r"[ACGTRYSWKMBDHVNacgtryswkmbdhvn]+", line):
                    raise ValueError(f"{path}:{line_number}: secuencia FASTA inválida")
                sequences[name].append(line.upper())
    if not sequences or not sequences[name]:
        raise ValueError(f"{path}: FASTA vacío o secuencia vacía")
    return MappingProxyType({key: "".join(parts) for key, parts in sequences.items()})

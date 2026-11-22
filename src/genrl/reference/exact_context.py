"""Comparación diagnóstica de enlaces completos con una referencia exacta."""

import re

from genrl.graph.evidence_case import _link_for
from genrl.prototypes.synthetic.reads import reverse_complement


def exact_link_context(case, candidate, max_examples=10, flank_length=20):
    """Busca el enlace completo en ambas hebras, sin inferir su corrección."""
    if isinstance(max_examples, bool) or not isinstance(max_examples, int) or max_examples < 0:
        raise ValueError("max_examples debe ser un entero no negativo")
    if isinstance(flank_length, bool) or not isinstance(flank_length, int) or flank_length < 0:
        raise ValueError("flank_length debe ser un entero no negativo")
    link = _link_for(case.graph, candidate)
    match = re.fullmatch(r"([0-9]+)M", link.overlap)
    left = case.graph.segments[candidate.left.segment].sequence
    right = case.graph.segments[candidate.right.segment].sequence
    if match is None or left is None or right is None:
        return {"estado": "no_evaluable", "motivo": "secuencia o solapamiento nM no disponible"}
    left, right = left.upper(), right.upper()
    if set(left + right) - set("ACGT") or any(set(seq) - set("ACGT") for seq in case.reference.values()):
        return {"estado": "no_evaluable", "motivo": "secuencias con símbolos distintos de ACGT"}
    left = left if candidate.left.orientation == "+" else reverse_complement(left)
    right = right if candidate.right.orientation == "+" else reverse_complement(right)
    overlap = int(match.group(1))
    if overlap >= min(len(left), len(right)) or (overlap and left[-overlap:] != right[:overlap]):
        return {"estado": "no_evaluable", "motivo": "solapamiento incompatible con las secuencias"}
    sequence = left + right[overlap:]
    count = 0
    examples = []
    for ref_name, reference in case.reference.items():
        for strand, pattern in (("+", sequence), ("-", reverse_complement(sequence))):
            start = reference.find(pattern)
            while start != -1:
                count += 1
                if len(examples) < max_examples:
                    before = reference[max(0, start - flank_length):start]
                    end = start + len(pattern)
                    after = reference[end:end + flank_length]
                    if strand == "-":
                        before, after = reverse_complement(after), reverse_complement(before)
                    examples.append({"referencia": ref_name, "inicio": start,
                                     "fin": end, "hebra": strand,
                                     "flanco_antes": before, "flanco_despues": after})
                start = reference.find(pattern, start + 1)
    return {
        "estado": "encontrado" if count else "sin_coincidencia_exacta",
        "ocurrencias_orientadas": count,
        "ejemplos": examples,
        "ejemplos_truncados": count > len(examples),
    }

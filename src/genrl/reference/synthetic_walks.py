"""Diagnóstico de recorridos sintéticos y cobertura con verdad de lecturas."""

import csv
import re
from pathlib import Path

from genrl.graph.alignment_parser import load_gaf
from genrl.graph.evidence_case import Candidate, _link_for
from genrl.prototypes.synthetic.reads import reverse_complement
from genrl.reference.fasta import load_fasta
from genrl.reference.verifier import OrientedSegment


def load_synthetic_truth(directory, reference):
    """Valida lecturas, orígenes y coordenadas de repeticiones del simulador."""
    directory = Path(directory)
    if len(reference) != 1:
        raise ValueError("Se requiere un solo genoma de referencia sintético")
    ref_name, genome = next(iter(reference.items()))
    reads = load_fasta(directory / "lecturas.fa")
    truth = {}
    with (directory / "verdad_lecturas.tsv").open(encoding="utf-8", newline="") as handle:
        rows = csv.DictReader(handle, delimiter="\t")
        if rows.fieldnames != ["id", "start", "strand", "errors"]:
            raise ValueError("Cabecera de verdad de lecturas inválida")
        for row in rows:
            name, strand = row["id"], row["strand"]
            if name in truth or name not in reads or strand not in ("+", "-"):
                raise ValueError(f"Lectura de verdad inválida o duplicada: {name}")
            try:
                start, errors = int(row["start"]), int(row["errors"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Coordenadas o errores inválidos para {name}") from exc
            seq = reads[name]
            end = start + len(seq)
            if start < 0 or end > len(genome) or errors < 0:
                raise ValueError(f"Origen fuera de referencia para {name}")
            expected = genome[start:end]
            if strand == "-":
                expected = reverse_complement(expected)
            if sum(a != b for a, b in zip(expected, seq)) != errors:
                raise ValueError(f"Lectura y verdad inconsistentes para {name}")
            truth[name] = (start, end, strand, errors, seq)
    if set(truth) != set(reads):
        raise ValueError("Los IDs de lecturas y verdad no coinciden")
    intervals = []
    with (directory / "repeticiones.tsv").open(encoding="utf-8", newline="") as handle:
        rows = csv.DictReader(handle, delimiter="\t")
        if rows.fieldnames != ["inicio", "fin"]:
            raise ValueError("Cabecera de repeticiones inválida")
        for index, row in enumerate(rows):
            try:
                start, end = int(row["inicio"]), int(row["fin"])
            except (TypeError, ValueError) as exc:
                raise ValueError("Intervalo de repetición inválido") from exc
            if not 0 <= start < end <= len(genome):
                raise ValueError("Intervalo de repetición fuera de referencia")
            intervals.append((index, start, end))
    return ref_name, genome, truth, intervals


def occurrences(genome, sequence):
    """Encuentra coincidencias orientadas, incluidas las solapadas."""
    for strand, pattern in (("+", sequence), ("-", reverse_complement(sequence))):
        start = genome.find(pattern)
        while start != -1:
            yield start, start + len(pattern), strand
            start = genome.find(pattern, start + 1)


def inspect_walk(case, segments, genome, truth, intervals):
    """Evalúa un recorrido simple de tres segmentos +/+ sin usarlo para actuar."""
    sequences = [case.graph.segments[name].sequence for name in segments]
    if any(seq is None or set(seq.upper()) - set("ACGT") for seq in sequences):
        return {"estado": "no_evaluable", "motivo": "segmento sin secuencia ACGT completa"}
    sequences = [seq.upper() for seq in sequences]
    overlaps = []
    for left, right in zip(segments, segments[1:]):
        candidate = Candidate(OrientedSegment(left, "+"), OrientedSegment(right, "+"))
        match = re.fullmatch(r"([0-9]+)M", _link_for(case.graph, candidate).overlap)
        if match is None:
            return {"estado": "no_evaluable", "motivo": "solapamiento no nM"}
        n = int(match.group(1))
        if n >= min(len(sequences[len(overlaps)]), len(sequences[len(overlaps) + 1])):
            return {"estado": "no_evaluable", "motivo": "solapamiento sin bases exclusivas"}
        if n and sequences[len(overlaps)][-n:] != sequences[len(overlaps) + 1][:n]:
            return {"estado": "no_evaluable", "motivo": "secuencias no coinciden en solapamiento"}
        overlaps.append(n)
    left, middle, right = sequences
    first, second = overlaps
    prefix = left + middle[first:]
    if second and prefix[-second:] != right[:second]:
        return {"estado": "no_evaluable", "motivo": "solapamiento incompatible con recorrido acumulado"}
    sequence = prefix + right[second:]
    middle_start = len(left) - first
    middle_end = middle_start + len(middle)
    positions = ((0, len(left)), (middle_start, middle_end),
                 (middle_end - second, len(sequence)))
    if any(sequence[start:end] != seq for (start, end), seq in zip(positions, sequences)):
        return {"estado": "no_evaluable", "motivo": "segmento incompatible con recorrido acumulado"}
    # Las lecturas deben alcanzar bases exclusivas de ambos segmentos externos.
    left_limit = middle_start
    right_limit = middle_end
    found = list(occurrences(genome, sequence))
    rows = []
    unique_cache = {}
    for start, end, strand in found:
        if strand == "+":
            central_start, central_end = start + middle_start, start + middle_end
            before, after = start + left_limit, start + right_limit
        else:
            central_start, central_end = end - middle_end, end - middle_start
            before, after = end - right_limit, end - left_limit
        mapped = [
            {"segmento": name,
             "inicio": start + a if strand == "+" else end - b,
             "fin": start + b if strand == "+" else end - a}
            for name, (a, b) in zip(segments, positions)
        ]
        spanning = []
        for name, (read_start, read_end, _, errors, seq) in truth.items():
            if read_start < before and read_end > after:
                if errors == 0:
                    if seq not in unique_cache:
                        unique_cache[seq] = len(list(occurrences(genome, seq))) == 1
                    unique = unique_cache[seq]
                else:
                    unique = None
                spanning.append({"id": name, "errores": errors,
                                 "mapeo_exacto_unico_en_referencia": unique})
        rows.append({
            "inicio": start, "fin": end, "hebra": strand,
            "segmento_central": [central_start, central_end],
            "segmentos_coordenadas": mapped,
            "intervalos_repeticion_solapados": [
                {"indice": i, "inicio": a, "fin": b}
                for i, a, b in intervals if a < central_end and b > central_start],
            "lecturas_que_cruzan_ambos_flancos": spanning,
        })
    return {"estado": "encontrado" if found else "sin_coincidencia_exacta",
            "ocurrencias_orientadas": len(found), "ocurrencias": rows}


def audit_synthetic_gaf(path, case, genome, truth):
    """Compara GAF exacto de dos segmentos con el origen simulado de cada lectura."""
    results = []
    for alignment in load_gaf(path, case.graph):
        name = alignment.query
        if name not in truth:
            raise ValueError(f"GAF contiene lectura sin verdad: {name}")
        read_start, read_end, strand, _, sequence = truth[name]
        if (len(alignment.path) != 2 or any(o != "+" for _, o in alignment.path)
                or alignment.strand != "+" or alignment.query_start != 0
                or alignment.query_end != len(sequence) or alignment.query_length != len(sequence)):
            results.append({"lectura": name, "estado": "no_evaluable",
                            "motivo": "solo se admite GAF de lectura completa y dos segmentos +/+"})
            continue
        left, right = (case.graph.segments[segment].sequence for segment, _ in alignment.path)
        candidate = Candidate(*(OrientedSegment(*segment) for segment in alignment.path))
        overlap = re.fullmatch(r"([0-9]+)M", _link_for(case.graph, candidate).overlap)
        if left is None or right is None or overlap is None:
            results.append({"lectura": name, "estado": "no_evaluable",
                            "motivo": "secuencia o solapamiento no disponible"})
            continue
        left, right = left.upper(), right.upper()
        n = int(overlap.group(1))
        if (set(left + right) - set("ACGT")
                or n >= min(len(left), len(right))
                or (n and left[-n:] != right[:n])):
            results.append({"lectura": name, "estado": "no_evaluable",
                            "motivo": "solapamiento o secuencia inválida"})
            continue
        path_sequence = left + right[n:]
        if (alignment.path_length != len(path_sequence)
                or path_sequence[alignment.path_start:alignment.path_end] != sequence):
            results.append({"lectura": name, "estado": "no_evaluable",
                            "motivo": "GAF no coincide exactamente con lectura y recorrido"})
            continue
        possible = list(occurrences(genome, path_sequence))
        if not possible:
            status = "no_evaluable"
        else:
            origins = {
                (start + alignment.path_start, start + alignment.path_end, "+")
                if direction == "+" else
                (end - alignment.path_end, end - alignment.path_start, "-")
                for start, end, direction in possible
            }
            status = ("compatible_origen" if (read_start, read_end, strand) in origins
                      else "incompatible_origen")
        results.append({"lectura": name, "estado": status,
                        "ocurrencias_exactas_recorrido": len(possible)})
    return results

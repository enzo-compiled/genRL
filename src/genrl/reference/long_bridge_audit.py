"""Audita puentes locales aproximados con el origen sintético de las lecturas."""

import csv
from collections import Counter

from genrl.bruijn.alinear import construir_siguientes
from genrl.bruijn.kmers import complemento_inverso
from genrl.graph.branch_inventory import inventory_branches
from genrl.graph.walk_validation import validate_walk
from genrl.reference.fasta import load_fasta


def load_long_truth(path, reads, genome):
    truth = {}
    with open(path, encoding="ascii", newline="") as file:
        rows = csv.DictReader(file, delimiter="\t")
        if rows.fieldnames != ["id", "inicio", "hebra", "largo_original", "errores"]:
            raise ValueError("Cabecera de verdad de lecturas largas inválida")
        for row in rows:
            name, strand = row["id"], row["hebra"]
            if name in truth or name not in reads or strand not in ("+", "-"):
                raise ValueError(f"Lectura de verdad inválida o duplicada: {name}")
            try:
                start, length, errors = int(row["inicio"]), int(row["largo_original"]), int(row["errores"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Coordenadas inválidas para {name}") from exc
            if start < 0 or length <= 0 or start + length > len(genome) or errors < 0:
                raise ValueError(f"Origen fuera del genoma para {name}")
            truth[name] = (start, start + length, strand)
    if set(truth) != set(reads):
        raise ValueError("Los identificadores FASTA y verdad no coinciden")
    return truth


def _reverse(node):
    return node[0], "-" if node[1] == "+" else "+"


def _positions(genome, seq):
    result = []
    start = genome.find(seq)
    while start >= 0:
        result.append(start)
        start = genome.find(seq, start + 1)
    return result


def audit_bridges(graph, alignments, reads, truth, genome, flank=20):
    if flank < 1:
        raise ValueError("El flanco debe ser positivo")
    candidates = {(b["segmento"], b["orientacion"]) for b in inventory_branches(graph)}
    by_zone = {f"{name}{orient}": [] for name, orient in candidates}
    successors = construir_siguientes(graph)
    seen = set()
    cache = {}
    for alignment in alignments:
        if alignment.query in seen or alignment.query not in truth:
            raise ValueError(f"Alineamiento duplicado o lectura sin verdad: {alignment.query}")
        seen.add(alignment.query)
        if alignment.query_length != len(reads[alignment.query]):
            raise ValueError(f"Longitud de lectura incorrecta: {alignment.query}")
        validate_walk(graph, alignment)
        path = alignment.path
        seqs = [graph.segments[name].sequence if strand == "+" else
                complemento_inverso(graph.segments[name].sequence) for name, strand in path]
        offsets = [0]
        for i in range(1, len(path)):
            overlap = successors[path[i - 1]][path[i]]
            if overlap and seqs[i - 1][-overlap:] != seqs[i][:overlap]:
                raise ValueError(f"Solapamiento incompatible en {alignment.query}")
            offsets.append(offsets[-1] + len(seqs[i - 1]) - overlap)
        start, end, read_strand = truth[alignment.query]
        expected_strand = read_strand if alignment.strand == "+" else ("-" if read_strand == "+" else "+")
        for i in range(1, len(path) - 1):
            ids = {path[i], _reverse(path[i])} & candidates
            if not ids:
                continue
            left_overlap = successors[path[i - 1]][path[i]]
            right_overlap = successors[path[i]][path[i + 1]]
            center = seqs[i]
            if (len(seqs[i - 1]) - left_overlap < flank
                    or len(seqs[i + 1]) - right_overlap < flank
                    or alignment.path_start > offsets[i] - flank
                    or alignment.path_end < offsets[i] + len(center) + flank):
                continue
            left = seqs[i - 1][len(seqs[i - 1]) - left_overlap - flank:len(seqs[i - 1]) - left_overlap]
            window = left + center + seqs[i + 1][right_overlap:right_overlap + flank]
            if window not in cache:
                cache[window] = {
                    "+": _positions(genome, window),
                    "-": _positions(genome, complemento_inverso(window)),
                }
            all_positions = cache[window]
            local = [pos for pos in all_positions[expected_strand]
                     if start <= pos and pos + len(window) <= end]
            if len(local) == 1:
                status = "consistente_origen"
            elif len(local) > 1:
                status = "ambiguo_origen"
            elif all_positions["+"] or all_positions["-"]:
                status = "fuera_origen_o_hebra"
            else:
                status = "sin_coincidencia_exacta"
            record = {"lectura": alignment.query, "estado": status,
                      "entrada": list(path[i - 1]), "segmento": list(path[i]),
                      "salida": list(path[i + 1]), "hebra_esperada": expected_strand,
                      "ocurrencias_en_origen": len(local)}
            for name, orientation in ids:
                by_zone[f"{name}{orientation}"].append(record)
    return by_zone


def summarize_policy(zones, orders, budget):
    runs = []
    for order in orders:
        prefix = order[:budget]
        if len(set(prefix)) != len(prefix) or any(zone not in zones for zone in prefix):
            raise ValueError("Orden de política duplicado o con zonas inexistentes")
        counts = Counter()
        for zone in prefix:
            records = zones[zone]
            counts["con_puente_propuesto"] += bool(records)
            counts["con_puente_consistente_origen"] += any(r["estado"] == "consistente_origen" for r in records)
        runs.append({"zonas": len(prefix),
                     "con_puente_propuesto": counts["con_puente_propuesto"],
                     "con_puente_consistente_origen": counts["con_puente_consistente_origen"]})
    if not runs or not runs[0]["zonas"]:
        raise ValueError("Se necesita un orden no vacío")
    if any(run["zonas"] != runs[0]["zonas"] for run in runs):
        raise ValueError("Los episodios deben tener prefijos del mismo tamaño")
    return {
        "episodios": len(runs), "zonas_por_prefijo": runs[0]["zonas"],
        "media_zonas_puente_propuesto": sum(x["con_puente_propuesto"] for x in runs) / len(runs),
        "media_zonas_consistentes_origen": sum(x["con_puente_consistente_origen"] for x in runs) / len(runs),
        "episodios_detalle": runs,
    }


def load_inputs(gfa, gaf, fasta, truth_file, reference):
    from genrl.graph.alignment_parser import load_gaf
    from genrl.graph.gfa_parser import load_gfa

    graph = load_gfa(gfa)
    reads = load_fasta(fasta)
    ref = load_fasta(reference)
    if len(ref) != 1:
        raise ValueError("Se requiere una sola referencia sintética")
    genome = next(iter(ref.values()))
    truth = load_long_truth(truth_file, reads, genome)
    alignments = load_gaf(gaf, graph)
    return graph, reads, truth, genome, alignments

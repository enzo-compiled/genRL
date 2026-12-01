"""Prepara un caso evidence experimental a partir de un grafo sintético."""

import argparse
from collections import Counter, defaultdict
import json
import math
import os
from pathlib import Path
import re
import statistics

from genrl.bruijn.alinear import (alinear_lectura, construir_indice, construir_siguientes,
                                  leer_fasta_con_nombres, linea_gaf)
from genrl.graph.evidence_config import load_evidence_config
from genrl.graph.gfa_parser import load_gfa, valid_name
from genrl.reference.fasta import load_fasta
from genrl.prototypes.synthetic.reads import reverse_complement


def occurrences(sequence, pattern):
    start = sequence.find(pattern)
    while start != -1:
        yield start
        start = sequence.find(pattern, start + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--caso", required=True, help="Directorio con grafo.gfa, lecturas.fa y genoma.fa")
    parser.add_argument("--salida", required=True, help="Directorio nuevo para los archivos del adaptador")
    parser.add_argument("--cobertura-unica", type=float, required=True,
                        help="Cobertura de referencia positiva estimada por el usuario")
    parser.add_argument("--ambas-hebras", action="store_true",
                        help="Contar los k-mers de las lecturas en ambas hebras (cobertura de k-mers)")
    parser.add_argument("--largas", help="Lecturas largas FASTA (.gz opcional): se alinean al grafo y "
                                         "se usan como evidencia con support_mode spanning")
    parser.add_argument("--ka", type=int, default=17, help="Largo de las anclas al alinear las largas")
    parser.add_argument("--min-flank", type=int, default=20,
                        help="Bases mínimas a cada lado de un enlace para que una larga lo apoye")
    args = parser.parse_args()
    if args.ka < 8 or args.min_flank < 0:
        parser.error("--ka debe ser al menos 8 y --min-flank no negativo")
    if not math.isfinite(args.cobertura_unica) or args.cobertura_unica <= 0:
        parser.error("--cobertura-unica debe ser positiva y finita")

    source = Path(args.caso).resolve()
    output = Path(args.salida).resolve()
    if output.exists():
        parser.error("el directorio de salida ya existe; elige uno nuevo")
    try:
        graph = load_gfa(source / "grafo.gfa")
        reads = load_fasta(source / "lecturas.fa")
        reference = load_fasta(source / "genoma.fa")
        if len(reference) != 1:
            raise ValueError("se requiere un único genoma de referencia")
        if not graph.links or any(segment.sequence is None for segment in graph.segments.values()):
            raise ValueError("el grafo necesita enlaces y secuencias completas")
        if any(set(sequence) - set("ACGT") for sequence in reads.values()):
            raise ValueError("las lecturas deben contener solo A, C, G y T")

        def oriented(name, orientation):
            sequence = graph.segments[name].sequence
            return sequence if orientation == "+" else reverse_complement(sequence)

        edge_sequences = []
        outgoing = defaultdict(list)
        overlaps = set()
        for link in graph.links:
            match = re.fullmatch(r"([0-9]+)M", link.overlap)
            if match is None:
                raise ValueError("solo se admiten enlaces con solapamiento nM")
            overlap = int(match.group(1))
            left = oriented(link.source, link.source_orientation)
            right = oriented(link.target, link.target_orientation)
            if overlap <= 0 or overlap >= min(len(left), len(right)) or left[-overlap:] != right[:overlap]:
                raise ValueError("solapamiento inválido o sin bases únicas a ambos lados")
            overlaps.add(overlap)
            spelled = left + right[overlap:]
            edge_sequences.append((link, spelled, len(left) - overlap, len(left)))
            outgoing[(link.source, link.source_orientation)].append(link)
        if len(overlaps) != 1:
            raise ValueError("se requiere un único solapamiento k-1 en todos los enlaces")
        overlap = next(iter(overlaps))
        k = overlap + 1
        zones = []
        for (name, orientation), links in outgoing.items():
            if len(links) < 2:
                continue
            endpoints = [(link.target, link.target_orientation) for link in links]
            zone_id = name if orientation == "+" else f"{name}{orientation}"
            if len(set(endpoints)) != len(endpoints):
                raise ValueError(f"enlaces duplicados en la zona {zone_id}")
            zones.append({
                "id": zone_id, "repeat_segment": name,
                "candidates": [
                    {"left": {"segment": link.source, "orientation": link.source_orientation},
                     "right": {"segment": link.target, "orientation": link.target_orientation}}
                    for link in links
                ],
            })
        if not zones:
            raise ValueError("el grafo no contiene bifurcaciones salientes")

        kmers = Counter()
        for sequence in reads.values():
            for version in ((sequence, reverse_complement(sequence)) if args.ambas_hebras else (sequence,)):
                kmers.update(version[i:i + k] for i in range(len(version) - k + 1))
        coverage = {}
        for zone in zones:
            sequence = graph.segments[zone["repeat_segment"]].sequence
            counts = [kmers[sequence[i:i + k]] for i in range(len(sequence) - k + 1)]
            if not counts:
                raise ValueError("un segmento de zona es más corto que k")
            coverage[zone["repeat_segment"]] = statistics.median(counts)

        gaf = []
        if args.largas:
            # lecturas largas: se alinean al grafo con anclas de k-mers (alineamiento aproximado)
            index = construir_indice(graph, args.ka)
            successors = construir_siguientes(graph)
            evidence_lengths = []
            for name, read in leer_fasta_con_nombres(args.largas):
                evidence_lengths.append(len(read))
                if not valid_name(name) or set(read) - set("ACGT"):
                    continue
                alignment = alinear_lectura(name, read, graph, index, successors, args.ka)
                if alignment is not None:
                    gaf.append(linea_gaf(alignment) + "\n")
            evidence_total = len(evidence_lengths)
        else:
            arrow = {"+": ">", "-": "<"}
            for name, read in reads.items():
                matches = []
                for link, sequence, left_end, right_start in edge_sequences:
                    for start in occurrences(sequence, read):
                        if start < left_end and start + len(read) > right_start:
                            matches.append((link, sequence, start))
                    if next(occurrences(reverse_complement(sequence), read), None) is not None:
                        matches.append(None)
                if any(next(occurrences(segment.sequence, read), None) is not None
                       or next(occurrences(reverse_complement(segment.sequence), read), None) is not None
                       for segment in graph.segments.values()):
                    continue
                if len(matches) != 1 or matches[0] is None:
                    continue
                link, sequence, start = matches[0]
                length = len(read)
                path = (f"{arrow[link.source_orientation]}{link.source}"
                        f"{arrow[link.target_orientation]}{link.target}")
                gaf.append(f"{name}\t{length}\t0\t{length}\t+\t{path}"
                           f"\t{len(sequence)}\t{start}\t{start + length}\t{length}\t{length}\t1\n")
            evidence_lengths = [len(read) for read in reads.values()]
            evidence_total = len(reads)

        ref_name, genome = next(iter(reference.items()))
        placements = {}
        for name, segment in graph.segments.items():
            entries = []
            for orientation, sequence in (("+", segment.sequence), ("-", reverse_complement(segment.sequence))):
                entries.extend({"reference": ref_name, "start": start, "end": start + len(sequence),
                                "orientation": orientation} for start in occurrences(genome, sequence))
            if entries:
                placements[name] = entries

        lengths = sorted(evidence_lengths, reverse=True)
        total, cumulative, n50 = sum(lengths), 0, None
        for length in lengths:
            cumulative += length
            if 2 * cumulative >= total:
                n50 = length
                break
        if n50 is None:
            raise ValueError("no hay lecturas para calcular N50")
        output.mkdir(parents=True, exist_ok=False)
        (output / "lecturas.gaf").write_text("".join(gaf), encoding="ascii")
        config = {
            "gfa": os.path.relpath(source / "grafo.gfa", output),
            "gaf": "lecturas.gaf",
            "reference": os.path.relpath(source / "genoma.fa", output),
            "zones": zones, "coverage": coverage, "unique_coverage": args.cobertura_unica,
            "ont_n50": n50, "placements": placements,
            "max_gap": 0, "max_overlap": overlap,
            "support_mode": "spanning" if args.largas else "partial", "join_overlap_mode": "exact",
        }
        if args.largas:
            config["min_flank"] = args.min_flank
        config_path = output / "case.json"
        config_path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        case, _ = load_evidence_config(config_path)
        supported = sum(zone[1][2] > 0 for zone in case.zones)
        print(f"Zonas: {len(zones)}; lecturas alineadas: {len(gaf)}/{evidence_total}; "
              f"zonas con soporte: {supported}/{len(zones)}")
        if supported < len(zones):
            print("Advertencia: zonas sin soporte utilizable se desempatarán por orden de entrada.")
        print(f"Configuración: {config_path}")
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()

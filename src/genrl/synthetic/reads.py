"""Simulacion de lecturas cortas y escritura de FASTA y verdad conocida."""

import random

_COMPLEMENT = str.maketrans("ACGT", "TGCA")


def reverse_complement(seq):
    return seq.translate(_COMPLEMENT)[::-1]


def simulate_reads(genome, read_length, coverage, error_rate, seed):
    """Simula lecturas cortas de ambas hebras con errores de sustitucion.

    Devuelve tuplas (id, secuencia, inicio, hebra, errores). `inicio` es la
    posicion 0-based en el genoma, tambien para lecturas de la hebra '-'.
    """
    if not 0 < read_length <= len(genome):
        raise ValueError("read_length debe estar entre 1 y la longitud del genoma")
    if coverage <= 0 or not 0 <= error_rate <= 1:
        raise ValueError("coverage o error_rate invalidos")

    rng = random.Random(seed)
    count = max(1, round(coverage * len(genome) / read_length))
    reads = []
    for i in range(count):
        start = rng.randrange(0, len(genome) - read_length + 1)
        seq = list(genome[start:start + read_length])
        errors = 0
        for j in range(read_length):
            if rng.random() < error_rate:
                seq[j] = rng.choice([b for b in "ACGT" if b != seq[j]])
                errors += 1
        seq = "".join(seq)
        strand = rng.choice("+-")
        if strand == "-":
            seq = reverse_complement(seq)
        reads.append((f"read{i}", seq, start, strand, errors))
    return reads


def write_fasta(path, records):
    """Escribe pares (id, secuencia) sin informacion de verdad en el encabezado."""
    with open(path, "w", encoding="ascii") as handle:
        for name, seq in records:
            handle.write(f">{name}\n{seq}\n")


def write_truth(path, reads):
    """Escribe el origen de cada lectura; no debe llegar al agente como entrada."""
    with open(path, "w", encoding="ascii") as handle:
        handle.write("id\tstart\tstrand\terrors\n")
        for name, _, start, strand, errors in reads:
            handle.write(f"{name}\t{start}\t{strand}\t{errors}\n")

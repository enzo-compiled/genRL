"""Genoma sintetico con repeticiones insertadas a proposito."""

import random

_BASES = "ACGT"


def random_genome(length, seed, repeat_length=0, repeat_copies=0, repeat_divergence=0.0,
                  repeat_families=1):
    """Devuelve un genoma aleatorio y los intervalos (inicio, fin) de repeticion.

    Cada copia se coloca en su propia franja del genoma, sin solapamiento;
    los intervalos se agrupan por familia. `repeat_divergence` es la
    probabilidad de cambiar cada base de una copia.
    """
    if length <= 0:
        raise ValueError("length debe ser positivo")
    if repeat_length < 0 or repeat_copies < 0 or not 0 <= repeat_divergence <= 1:
        raise ValueError("parametros de repeticion invalidos")
    if repeat_copies and repeat_length == 0:
        raise ValueError("repeat_length debe ser positivo si hay copias")
    if isinstance(repeat_families, bool) or not isinstance(repeat_families, int) or repeat_families < 1:
        raise ValueError("repeat_families debe ser un entero positivo")
    if repeat_families * repeat_copies * repeat_length > length // 2:
        raise ValueError("las repeticiones no pueden ocupar mas de la mitad del genoma")

    rng = random.Random(seed)
    genome = [rng.choice(_BASES) for _ in range(length)]
    intervals = []
    if repeat_copies:
        units = [genome[i * repeat_length:(i + 1) * repeat_length]
                 for i in range(repeat_families)]
        slot = length // (repeat_copies * repeat_families)
        for i in range(repeat_copies * repeat_families):
            start = i * slot + rng.randrange(0, slot - repeat_length + 1)
            copy = list(units[i // repeat_copies])
            for j in range(repeat_length):
                if rng.random() < repeat_divergence:
                    copy[j] = rng.choice([b for b in _BASES if b != copy[j]])
            genome[start:start + repeat_length] = copy
            intervals.append((start, start + repeat_length))
    return "".join(genome), intervals

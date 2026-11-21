"""Genoma sintetico con repeticiones insertadas a proposito."""

import random

_BASES = "ACGT"


def random_genome(length, seed, repeat_length=0, repeat_copies=0, repeat_divergence=0.0):
    """Devuelve un genoma aleatorio y los intervalos (inicio, fin) de repeticion.

    Cada copia se coloca en su propia franja del genoma, sin solapamiento;
    `repeat_divergence` es la probabilidad de cambiar cada base de una copia.
    """
    if length <= 0:
        raise ValueError("length debe ser positivo")
    if repeat_length < 0 or repeat_copies < 0 or not 0 <= repeat_divergence <= 1:
        raise ValueError("parametros de repeticion invalidos")
    if repeat_copies and repeat_length == 0:
        raise ValueError("repeat_length debe ser positivo si hay copias")
    if repeat_copies * repeat_length > length // 2:
        raise ValueError("las repeticiones no pueden ocupar mas de la mitad del genoma")

    rng = random.Random(seed)
    genome = [rng.choice(_BASES) for _ in range(length)]
    intervals = []
    if repeat_copies:
        unit = genome[:repeat_length]
        slot = length // repeat_copies
        for i in range(repeat_copies):
            start = i * slot + rng.randrange(0, slot - repeat_length + 1)
            copy = list(unit)
            for j in range(repeat_length):
                if rng.random() < repeat_divergence:
                    copy[j] = rng.choice([b for b in _BASES if b != copy[j]])
            genome[start:start + repeat_length] = copy
            intervals.append((start, start + repeat_length))
    return "".join(genome), intervals

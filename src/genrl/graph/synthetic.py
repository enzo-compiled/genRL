"""Casos sintéticos reproducibles; no son grafos de De Bruijn."""

import random


def make_case(seed):
    rng = random.Random(seed)
    zones = []
    for index in range(rng.randint(3, 10)):
        graph = rng.random()
        ont = rng.random()
        hic_available = rng.random() < 0.5
        hic = rng.random() if hic_available else 0.0
        correct = rng.random() < (0.25 + 0.6 * ont)
        zones.append({
            "id": f"zone-{index}",
            "ambiguity": rng.random(),
            "features": [graph, rng.random(), ont, rng.random(),
                         rng.random(), hic, float(hic_available)],
            "selected_path": f"path-{index}",
            "is_correct": correct,
            "gain": rng.random() * 0.1,
        })
    return zones

"""Construcción de observaciones para zonas sintéticas."""

import numpy as np

K = 8
F = 8
FEATURE_NAMES = (
    "is_valid",
    "multiplicity",
    "rel_length_ont",
    "ont_span_support",
    "ont_consensus_margin",
    "local_topology_deg",
    "hic_margin",
    "hic_available",
)


def build_features(zones):
    """Devuelve filas ordenadas por ambigüedad y sus identificadores."""
    ordered = sorted(zones, key=lambda zone: (-zone["ambiguity"], zone["id"]))[:K]
    matrix = np.zeros((K, F), dtype=np.float32)
    for i, zone in enumerate(ordered):
        features = np.asarray(zone["features"], dtype=np.float32)
        if features.shape != (F - 1,) or not np.isfinite(features).all():
            raise ValueError(f"Características inválidas para {zone['id']}")
        if (features < 0).any() or (features > 1).any():
            raise ValueError(f"Características fuera de rango para {zone['id']}")
        matrix[i] = np.concatenate(([1.0], features))
    return matrix, [zone["id"] for zone in ordered]

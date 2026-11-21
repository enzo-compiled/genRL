"""Caso didáctico acoplado; sus valores no representan mediciones reales."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    path: str
    score: float


@dataclass(frozen=True)
class EvidenceEffect:
    source_path: str
    target_zone: str
    target_path: str
    increment: float


@dataclass(frozen=True)
class Zone:
    id: str
    features: tuple
    candidates: tuple
    true_path: str
    gain: float


@dataclass(frozen=True)
class CoupledCase:
    zones: tuple
    effects: tuple


def make_coupled_case():
    """Construye el caso base inmutable A -> B con dos caminos por zona."""
    return CoupledCase(
        zones=(
            Zone("A", (0.4, 0.2, 0.9, 0.8, 0.2, 0.0, 0.0),
                 (Candidate("A1", 0.9), Candidate("A2", 0.18)), "A1", 0.1),
            Zone("B", (0.4, 0.2, 0.6, 1 / 3, 0.3, 0.0, 0.0),
                 (Candidate("B1", 0.4), Candidate("B2", 0.6)), "B1", 0.1),
        ),
        effects=(EvidenceEffect("A1", "B", "B1", 0.6),),
    )


def episode_zones(case):
    """Crea un estado mutable separado del caso base inmutable."""
    return [
        {
            "id": zone.id,
            "features": list(zone.features),
            "ambiguity": 1.0 - zone.features[3],
            "candidates": [{"path": c.path, "score": c.score} for c in zone.candidates],
            "true_path": zone.true_path,
            "gain": zone.gain,
        }
        for zone in case.zones
    ]


def select_path(zone):
    """Selecciona por evidencia observada, sin consultar la verdad."""
    return min(zone["candidates"], key=lambda candidate: (-candidate["score"], candidate["path"]))["path"]


def apply_effects(case, zones, resolved, selected_path):
    """Actualiza solo evidencia del episodio de zonas vecinas pendientes."""
    for effect in case.effects:
        if effect.source_path != selected_path or effect.target_zone in resolved:
            continue
        zone = next(zone for zone in zones if zone["id"] == effect.target_zone)
        candidate = next(c for c in zone["candidates"] if c["path"] == effect.target_path)
        candidate["score"] = min(1.0, candidate["score"] + effect.increment)
        scores = sorted((c["score"] for c in zone["candidates"]), reverse=True)
        margin = (scores[0] - scores[1]) / scores[0] if scores[0] else 0.0
        zone["features"][2] = scores[0]
        zone["features"][3] = margin
        zone["ambiguity"] = 1.0 - margin

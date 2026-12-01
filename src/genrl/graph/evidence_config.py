"""Carga de configuración JSON del escenario de evidencias para el CLI."""

import json
import math
from pathlib import Path

from genrl.graph.evidence_case import Candidate, ZoneSpec, load_evidence_case
from genrl.reference.verifier import OrientedSegment, Placement


def _object(value, required, optional=()):
    if not isinstance(value, dict):
        raise ValueError("Se esperaba un objeto JSON")
    missing = set(required) - value.keys()
    extra = value.keys() - set(required) - set(optional)
    if missing or extra:
        raise ValueError(f"Campos faltantes: {sorted(missing)}; desconocidos: {sorted(extra)}")
    return value


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{label} debe ser texto no vacío sin espacios exteriores")
    return value


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} debe ser un número finito")
    return value


def _integer(value, label):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} debe ser un entero")
    return value


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Campo JSON duplicado: {key}")
        result[key] = value
    return result


def load_evidence_config(config_path):
    """Devuelve el caso y las rutas de entrada; rutas relativas al JSON."""
    config_path = Path(config_path).resolve()
    with config_path.open(encoding="utf-8") as handle:
        data = json.load(handle, object_pairs_hook=_unique_pairs)
    _object(data, ("gfa", "gaf", "reference", "zones", "coverage", "unique_coverage",
                   "ont_n50", "placements", "max_gap", "max_overlap"),
            ("hic", "support_mode", "join_overlap_mode", "min_flank"))

    def file_path(value, label):
        return (config_path.parent / _text(value, label)).resolve()

    gfa = file_path(data["gfa"], "gfa")
    gaf = file_path(data["gaf"], "gaf")
    reference = file_path(data["reference"], "reference")
    input_paths = {config_path, gfa, gaf, reference}
    hic_path = hic_scale = None
    if "hic" in data:
        hic = _object(data["hic"], ("path", "scale"))
        hic_path = file_path(hic["path"], "hic.path")
        hic_scale = _number(hic["scale"], "hic.scale")
        input_paths.add(hic_path)

    def segment(value):
        _object(value, ("segment", "orientation"))
        return OrientedSegment(_text(value["segment"], "segment"), _text(value["orientation"], "orientation"))

    if not isinstance(data["zones"], list):
        raise ValueError("zones debe ser una lista")
    zones = []
    for zone in data["zones"]:
        _object(zone, ("id", "repeat_segment", "candidates"))
        if not isinstance(zone["candidates"], list):
            raise ValueError("candidates debe ser una lista")
        candidates = []
        for candidate in zone["candidates"]:
            _object(candidate, ("left", "right"))
            candidates.append(Candidate(segment(candidate["left"]), segment(candidate["right"])))
        zones.append(ZoneSpec(_text(zone["id"], "id"), _text(zone["repeat_segment"], "repeat_segment"), tuple(candidates)))

    if not isinstance(data["coverage"], dict) or not isinstance(data["placements"], dict):
        raise ValueError("coverage y placements deben ser objetos")
    coverage = {_text(name, "segmento de coverage"): _number(value, "coverage")
                for name, value in data["coverage"].items()}
    placements = {}
    for name, rows in data["placements"].items():
        _text(name, "segmento de placements")
        if not isinstance(rows, list):
            raise ValueError("Cada valor de placements debe ser una lista")
        entries = []
        for row in rows:
            _object(row, ("reference", "start", "end", "orientation"))
            entries.append(Placement(_text(row["reference"], "reference"), _integer(row["start"], "start"),
                                     _integer(row["end"], "end"), _text(row["orientation"], "orientation")))
        placements[name] = tuple(entries)
    case = load_evidence_case(
        gfa_path=gfa, gaf_path=gaf, reference_path=reference, zones=tuple(zones),
        coverage=coverage, unique_coverage=_number(data["unique_coverage"], "unique_coverage"),
        ont_n50=_number(data["ont_n50"], "ont_n50"), placements=placements,
        max_gap=_integer(data["max_gap"], "max_gap"), max_overlap=_integer(data["max_overlap"], "max_overlap"),
        hic_path=hic_path, hic_scale=hic_scale,
        support_mode=_text(data.get("support_mode", "complete"), "support_mode"),
        join_overlap_mode=_text(data.get("join_overlap_mode", "tolerant"), "join_overlap_mode"),
        min_flank=_integer(data.get("min_flank", 20), "min_flank"),
    )
    return case, input_paths


def ensure_output_safe(output, input_paths):
    """Evita sobrescribir entradas incluso mediante enlaces simbólicos o duros."""
    target = Path(output)
    if not target.suffix:
        target = Path(str(target) + ".zip")
    if target.is_dir():
        raise ValueError(f"El checkpoint no puede ser un directorio: {target}")
    resolved = target.resolve()
    for source in input_paths:
        source = Path(source)
        if resolved == source.resolve() or (target.exists() and source.exists() and target.samefile(source)):
            raise ValueError(f"El checkpoint no puede sobrescribir una entrada: {source}")


def load_evidence_list(list_path):
    """Carga una lista JSON de configuraciones relativas a la lista."""
    list_path = Path(list_path).resolve()
    with list_path.open(encoding="utf-8") as handle:
        paths = json.load(handle, object_pairs_hook=_unique_pairs)
    if not isinstance(paths, list) or not paths:
        raise ValueError("La lista debe ser un arreglo JSON no vacío de rutas")
    configs = [(list_path.parent / _text(path, "ruta de caso")).resolve() for path in paths]
    if len(set(configs)) != len(configs):
        raise ValueError("La lista contiene rutas de caso duplicadas")
    cases, inputs = [], {list_path}
    modes = set()
    for path in configs:
        with path.open(encoding="utf-8") as handle:
            config = json.load(handle, object_pairs_hook=_unique_pairs)
        if not isinstance(config, dict):
            raise ValueError(f"{path}: se esperaba un objeto JSON")
        modes.add((_text(config.get("support_mode", "complete"), "support_mode"),
                   _text(config.get("join_overlap_mode", "tolerant"), "join_overlap_mode"),
                   config.get("min_flank")))
        case, case_inputs = load_evidence_config(path)
        cases.append(case)
        inputs.update(case_inputs)
    if len(modes) != 1:
        raise ValueError("Los casos deben usar los mismos modos de soporte y unión")
    return tuple(cases), inputs, tuple(configs)

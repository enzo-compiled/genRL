"""Reúne los informes del piloto y la evaluación 200k en un directorio nuevo."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]
TRAIN = {
    101: "data/processed/piloto-200k-semilla-101",
    202: "data/processed/piloto-200k-semilla-202",
    **{seed: f"data/processed/extension-200k/train/semilla-{seed}" for seed in range(301, 305)},
}
VALIDATION = {seed: f"data/processed/extension-200k/validacion/semilla-{seed}" for seed in (305, 306)}


def read_json(path):
    with (ROOT / path).open(encoding="utf-8") as file:
        return json.load(file)


def write_csv(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def export(destination):
    sources = [
        "checkpoints/prioridad-topologica-01/entrenamiento.json",
        "outputs/prioridad-topologica-validacion-01.json",
        *(f"outputs/puentes-largas-validacion-{seed}-v2.json" for seed in VALIDATION),
    ]
    for seed, directory in TRAIN.items():
        sources.extend(f"{directory}/{name}" for name in (
            "evaluacion_topologica_30000.json", "inventario_30000.json",
            "simplicidad_30000.json", "simplicidad_vecindad_30000.json",
            "validacion_lecturas.json",
        ))
        if seed in (101, 202):
            sources.append(f"{directory}/resumen.csv")
    sources.extend(f"{directory}/validacion_lecturas.json" for directory in VALIDATION.values())
    for source in sources:
        if not (ROOT / source).is_file():
            raise FileNotFoundError(f"Falta el informe de origen: {source}")

    ranking = read_json("outputs/prioridad-topologica-validacion-01.json")
    cases = {case["grafo"]: case for case in ranking["casos"]}
    if len(cases) != len(ranking["casos"]):
        raise ValueError("Grafo duplicado en informe de ranking")
    bridges = {seed: read_json(f"outputs/puentes-largas-validacion-{seed}-v2.json")
               for seed in VALIDATION}

    pilot_rows, topology_rows, policy_rows, bridge_rows, bridge_states, bridge_runs = [], [], [], [], [], []
    for seed, directory in TRAIN.items():
        if seed in (101, 202):
            with (ROOT / directory / "resumen.csv").open(encoding="utf-8", newline="") as file:
                pilot_rows.extend({"semilla": seed, **row} for row in csv.DictReader(file))
        report = read_json(f"{directory}/evaluacion_topologica_30000.json")
        topology_rows.append({
            "semilla": seed, "particion": "entrenamiento",
            **{k: report[k] for k in ("esperadas", "detectadas", "coincidentes",
                "registros_duplicados", "precision_topologica", "exhaustividad_topologica")},
            **{f"cantidad_{k}": len(report[k]) for k in
               ("faltantes", "adicionales", "vecindades_discrepantes")},
        })
    for seed, directory in VALIDATION.items():
        graph = f"{directory}/grafo_30000.gfa"
        case, bridge = cases[graph], bridges[seed]
        if bridge["entradas"]["gfa"] != graph:
            raise ValueError(f"Grafo inconsistente en informe de puentes: {seed}")
        bridge_rows.append({"semilla": seed, **{k: bridge[k] for k in (
            "lecturas_totales", "alineamientos", "lecturas_con_alineamiento",
            "bifurcaciones_orientadas", "zonas_con_puente_propuesto",
            "zonas_con_puente_consistente_origen", "flanco_pb", "presupuesto")}})
        bridge_states.extend({"semilla": seed, "estado": state, "registros": count}
                             for state, count in bridge["estados_propuestas_zona_lectura"].items())
        for policy, value in case["politicas"].items():
            bridge_policy = bridge["comparacion_prefijos"][policy]
            episodes = value["episodios"]
            if len(episodes) != len(bridge_policy["episodios_detalle"]):
                raise ValueError(f"Número de episodios inconsistente: {seed} {policy}")
            for index, (episode, bridge_episode) in enumerate(
                    zip(episodes, bridge_policy["episodios_detalle"]), start=1):
                if episode["presupuesto"] != bridge_episode["zonas"]:
                    raise ValueError(f"Prefijo inconsistente: {seed} {policy} episodio {index}")
                policy_rows.append({"semilla": seed, "politica": policy, "episodio": index,
                    **{k: episode[k] for k in ("presupuesto", "producto_medio_prefijo",
                        "inversiones", "pares_comparables", "fraccion_inversiones",
                        "recorrido_completo")}})
                bridge_runs.append({"semilla": seed, "politica": policy, "episodio": index,
                                    **bridge_episode})

    destination.mkdir(parents=True, exist_ok=False)
    original = destination / "originales"
    manifest = []
    for source in sources:
        target = original / source
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, target)
        manifest.append({"origen": source, "copia": str(target.relative_to(destination)),
                         "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
    tables = (
        ("piloto_volumenes.csv", pilot_rows),
        ("detector_topologico.csv", topology_rows),
        ("ranking_episodios.csv", policy_rows),
        ("puentes_resumen.csv", bridge_rows),
        ("puentes_estados.csv", bridge_states),
        ("puentes_episodios.csv", bridge_runs),
    )
    for name, rows in tables:
        if not rows:
            raise ValueError(f"No hay filas para {name}")
        write_csv(destination / name, list(rows[0]), rows)
    with (destination / "manifiesto.json").open("x", encoding="utf-8") as file:
        json.dump({"archivos_originales": manifest}, file, ensure_ascii=False, indent=2)
        file.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", required=True, help="Directorio nuevo para los resultados")
    args = parser.parse_args()
    try:
        export(Path(args.salida))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    print(f"Resultados exportados en {args.salida}")


if __name__ == "__main__":
    main()

"""Adapta los casos de un conjunto sintético y crea listas por partición."""

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conjunto", required=True, help="Directorio con manifest.json")
    parser.add_argument("--salida", required=True, help="Directorio nuevo de salida")
    parser.add_argument("--cobertura-unica", type=float, required=True)
    args = parser.parse_args()
    if not math.isfinite(args.cobertura_unica) or args.cobertura_unica <= 0:
        parser.error("--cobertura-unica debe ser positiva y finita")
    source = Path(args.conjunto).resolve()
    output = Path(args.salida).resolve()
    if output.exists():
        parser.error("el directorio de salida ya existe")
    try:
        with (source / "manifest.json").open(encoding="utf-8") as handle:
            manifest = json.load(handle)
        records = manifest["casos"]
        if not isinstance(records, list) or not records:
            raise ValueError("manifest sin casos")
        splits = {"train": [], "validacion": [], "prueba": []}
        seen = set()
        for record in records:
            split, directory = record["conjunto"], record["directorio"]
            if split not in splits or not isinstance(directory, str):
                raise ValueError("caso o partición inválida")
            path = (source / directory).resolve()
            if source not in path.parents or path in seen:
                raise ValueError("ruta fuera del conjunto o caso duplicado")
            seen.add(path)
            splits[split].append(path)
        if any(not items for items in splits.values()):
            raise ValueError("cada partición debe contener casos")
        output.mkdir(parents=True, exist_ok=False)
        adapter = Path(__file__).with_name("adaptar_evidencia_sintetica.py")
        for split, paths in splits.items():
            configs = []
            for index, path in enumerate(paths):
                destination = output / split / f"caso-{index:04d}"
                result = subprocess.run(
                    [sys.executable, str(adapter), "--caso", str(path), "--salida", str(destination),
                     "--cobertura-unica", str(args.cobertura_unica)],
                    text=True, capture_output=True,
                )
                if result.returncode:
                    raise ValueError(f"{path}: adaptación fallida:\n{result.stderr.strip()}")
                print(f"{split}/{index}: {result.stdout.strip()}")
                configs.append(f"{split}/caso-{index:04d}/case.json")
            (output / f"{split}.json").write_text(
                json.dumps(configs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Listas generadas en {output}")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, f"Error: {exc}. Si se creó, la salida parcial está en {output}\n")


if __name__ == "__main__":
    main()

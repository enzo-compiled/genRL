#!/usr/bin/env bash
set -euo pipefail

dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
bundle="$dir/Bandage_Ubuntu-x86-64_v0.9.0"
binary="$bundle/usr/bin/bandage"

if [[ ! -x "$binary" || ! -d "$bundle/usr/lib" ]]; then
    printf 'Bandage no está instalado en %s. Consulta README.md en la raíz del proyecto.\n' "$bundle" >&2
    exit 1
fi

export LD_LIBRARY_PATH="$bundle/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$binary" "$@"

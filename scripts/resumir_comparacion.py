"""Resume el JSON de comparar_politicas.py: una línea por política."""

import json
import sys


def leer_texto(ruta):
    """Lee el archivo aunque PowerShell lo haya guardado como UTF-16 o con BOM."""
    with open(ruta, "rb") as archivo:
        contenido = archivo.read()
    if contenido[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return contenido.decode("utf-16")
    return contenido.decode("utf-8-sig", errors="replace")


def main():
    if len(sys.argv) != 2:
        sys.exit("uso: python scripts/resumir_comparacion.py ARCHIVO.json")
    texto = leer_texto(sys.argv[1])
    if not texto.strip():
        sys.exit("el archivo está vacío: comparar_politicas.py no escribió nada")
    inicio = texto.find("{")
    if inicio == -1:
        sys.exit(f"no hay JSON en el archivo; empieza con: {texto[:200]!r}")
    # se ignora cualquier mensaje que haya antes de la llave inicial
    datos, _ = json.JSONDecoder().raw_decode(texto[inicio:])
    print(f"escenario: {datos['scenario']}  casos distintos: {datos['casos_distintos']}")
    for nombre, politica in datos["politicas"].items():
        resultados = politica["resultados"]
        decisiones = sum(resultados.values())
        por_episodio = decisiones / politica["episodios"]
        print(f"{nombre:24} episodios={politica['episodios']:3}  "
              f"recompensa_media={politica['recompensa_media']:8.2f}  "
              f"decisiones/episodio={por_episodio:.0f}  {resultados}")


if __name__ == "__main__":
    main()
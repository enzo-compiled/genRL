from pathlib import Path

def escribir_gfa(ruta, secuencias, enlaces, k):
    solapamiento = f"{k - 1}M"
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="ascii") as archivo:
        archivo.write("H\tVN:Z:1.0\n")
        for i, secuencia in enumerate(secuencias):
            archivo.write(f"S\tu{i}\t{secuencia}\n")
        for origen, destino in enlaces:
            archivo.write(f"L\tu{origen}\t+\tu{destino}\t+\t{solapamiento}\n")
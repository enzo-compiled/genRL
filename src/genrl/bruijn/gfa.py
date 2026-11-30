from pathlib import Path


def escribir_gfa(ruta, secuencias, enlaces, k):
    solapamiento = f"{k - 1}M"
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="ascii") as archivo:
        archivo.write("H\tVN:Z:1.0\n")
        for i, secuencia in enumerate(secuencias):
            archivo.write(f"S\tu{i}\t{secuencia}\n")
        for enlace in enlaces:
            if len(enlace) == 2:
                origen, destino = enlace
                orientacion_origen = orientacion_destino = "+"
            else:
                origen, orientacion_origen, destino, orientacion_destino = enlace
            archivo.write(f"L\tu{origen}\t{orientacion_origen}\tu{destino}\t{orientacion_destino}\t{solapamiento}\n")
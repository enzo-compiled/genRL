import gzip
from collections import Counter

def abrir_archivo(ruta):
    if str(ruta).endswith(".gz"):
        return gzip.open(ruta, "rt", encoding="ascii")
    return open(ruta, "r", encoding="ascii")

def leer_lecturas(ruta):
    with abrir_archivo(ruta) as archivo:
        primera = archivo.readline()
    if primera.startswith("@"):
        return _leer_fastq(ruta)
    if primera.startswith(">"):
        return _leer_fasta(ruta)
    raise ValueError("formato no reconocido: debe ser FASTA o FASTQ")

def _leer_fastq(ruta):
    with abrir_archivo(ruta) as archivo:
        for num_linea, linea in enumerate(archivo):
            if num_linea % 4 == 1:
                yield linea.strip().upper()

def _leer_fasta(ruta):
    secuencia = []
    with abrir_archivo(ruta) as archivo:
        for linea in archivo:
            linea = linea.strip()
            if linea.startswith(">"):
                if secuencia:
                    yield "".join(secuencia).upper()
                secuencia = []
            elif linea:
                secuencia.append(linea)
    if secuencia:
        yield "".join(secuencia).upper()

def contar_kmers(lecturas, k):
    if k < 2:
        raise ValueError("k debe ser al menos 2")
    conteo = Counter()
    for lectura in lecturas:
        for posicion in range(len(lectura) - k + 1):
            kmer = lectura[posicion:posicion + k]
            if set(kmer) <= set ("ACGT"):
                conteo[kmer] += 1
    return conteo
"""Valida integridad y formato de lecturas FASTQ/FASTA de forma streaming."""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path


_BASES = set("ACGTRYSWKMBDHVN")


class ReadStats:
    def __init__(self):
        self.records = 0
        self.bases = 0
        self.lengths = Counter()
        self.ambiguous = 0
        self.gc = 0
        self.quality_min = None
        self.quality_max = None

    def add(self, sequence, quality=None):
        seq = sequence.upper()
        invalid = set(seq) - _BASES
        if not seq or invalid:
            raise ValueError("secuencia vacía o con símbolos no IUPAC")
        length = len(seq)
        self.records += 1
        self.bases += length
        self.lengths[length] += 1
        self.ambiguous += sum(base not in "ACGT" for base in seq)
        self.gc += seq.count("G") + seq.count("C")
        if quality is not None:
            if len(quality) != length:
                raise ValueError("longitud de calidad distinta a la secuencia")
            for char in quality:
                score = ord(char)
                if not 33 <= score <= 126:
                    raise ValueError("carácter de calidad FASTQ fuera del rango ASCII imprimible")
                self.quality_min = score if self.quality_min is None else min(self.quality_min, score)
                self.quality_max = score if self.quality_max is None else max(self.quality_max, score)

    def report(self, path, format_name):
        ordered = sorted(self.lengths.items(), reverse=True)
        half = (self.bases + 1) // 2
        cumulative = n50 = 0
        for length, count in ordered:
            cumulative += length * count
            if cumulative >= half:
                n50 = length
                break
        return {
            "archivo": Path(path).name,
            "formato": format_name,
            "bytes": Path(path).stat().st_size,
            "registros": self.records,
            "bases": self.bases,
            "longitud_minima": min(self.lengths) if self.lengths else 0,
            "longitud_maxima": max(self.lengths) if self.lengths else 0,
            "longitud_media": self.bases / self.records if self.records else 0.0,
            "N50_lecturas": n50,
            "fraccion_GC": self.gc / self.bases if self.bases else 0.0,
            "fraccion_bases_ambiguas": self.ambiguous / self.bases if self.bases else 0.0,
            "calidad_ascii_minima": self.quality_min,
            "calidad_ascii_maxima": self.quality_max,
        }


def _open_text(path):
    path = Path(path)
    if path.suffix.lower() == ".gz":
        return gzip.open(path, "rt", encoding="ascii", newline="")
    return path.open("r", encoding="ascii", newline="")


def _fastq_records(path):
    with _open_text(path) as handle:
        line_number = 0
        while True:
            header = handle.readline()
            if not header:
                break
            line_number += 1
            sequence = handle.readline()
            plus = handle.readline()
            quality = handle.readline()
            line_number += 3
            if not sequence or not plus or not quality:
                raise ValueError(f"{path}: registro FASTQ truncado cerca de línea {line_number}")
            header = header.rstrip("\r\n")
            sequence = sequence.rstrip("\r\n")
            plus = plus.rstrip("\r\n")
            quality = quality.rstrip("\r\n")
            if not header.startswith("@") or len(header) < 2:
                raise ValueError(f"{path}:{line_number - 3}: encabezado FASTQ inválido")
            if not plus.startswith("+"):
                raise ValueError(f"{path}:{line_number - 1}: separador FASTQ inválido")
            if not sequence or len(sequence) != len(quality):
                raise ValueError(f"{path}:{line_number}: secuencia/calidad FASTQ inválida")
            yield header[1:], sequence, quality


def _fasta_records(path):
    with _open_text(path) as handle:
        name = None
        sequence = []
        line_number = 0
        for raw in handle:
            line_number += 1
            line = raw.strip()
            if line.startswith(">"):
                if name is not None:
                    if not sequence:
                        raise ValueError(f"{path}: registro FASTA vacío")
                    yield name, "".join(sequence), None
                name = line[1:].split(maxsplit=1)[0] if line[1:].strip() else ""
                if not name:
                    raise ValueError(f"{path}:{line_number}: encabezado FASTA vacío")
                sequence = []
            elif line:
                if name is None:
                    raise ValueError(f"{path}:{line_number}: secuencia antes del encabezado FASTA")
                sequence.append(line)
        if name is None:
            raise ValueError(f"{path}: FASTA vacío")
        if not sequence:
            raise ValueError(f"{path}: registro FASTA vacío")
        yield name, "".join(sequence), None


def _mate_key(header, expected_mate):
    fields = header.split()
    name = fields[0]
    suffix = f"/{expected_mate}"
    if name.endswith(("/1", "/2")):
        if not name.endswith(suffix):
            raise ValueError("indicador /1 o /2 no coincide con el archivo pareado")
        name = name[:-2]
    if len(fields) > 1 and fields[1][:1] in ("1", "2") and len(fields[1]) > 1 and fields[1][1] == ":":
        if fields[1][0] != str(expected_mate):
            raise ValueError("indicador Illumina de mate no coincide con el archivo")
    return name


def validate_fastq(path):
    stats = ReadStats()
    for header, sequence, quality in _fastq_records(path):
        try:
            stats.add(sequence, quality)
        except ValueError as exc:
            raise ValueError(f"{path}, registro {stats.records + 1}: {exc}") from exc
    if not stats.records:
        raise ValueError(f"{path}: FASTQ sin registros")
    return stats


def validate_fasta(path):
    stats = ReadStats()
    for name, sequence, _ in _fasta_records(path):
        try:
            stats.add(sequence)
        except ValueError as exc:
            raise ValueError(f"{path}, registro {stats.records + 1}: {exc}") from exc
    return stats


def validate_pair(path1, path2, label):
    stats1, stats2 = ReadStats(), ReadStats()
    with _open_text(path1) as first, _open_text(path2) as second:
        line_number = 0
        while True:
            h1, h2 = first.readline(), second.readline()
            if not h1 and not h2:
                break
            line_number += 1
            if not h1 or not h2:
                raise ValueError(f"{label}: los archivos tienen distinto número de registros")
            records1 = (h1, first.readline(), first.readline(), first.readline())
            records2 = (h2, second.readline(), second.readline(), second.readline())
            if any(not line for line in records1[1:] + records2[1:]):
                raise ValueError(f"{label}: FASTQ truncado cerca del par {line_number}")
            parsed = []
            for mate, rows in ((1, records1), (2, records2)):
                header, seq, plus, quality = (row.rstrip("\r\n") for row in rows)
                if not header.startswith("@") or len(header) < 2 or not plus.startswith("+"):
                    raise ValueError(f"{label}: estructura FASTQ inválida cerca del par {line_number}")
                if not seq or len(seq) != len(quality):
                    raise ValueError(f"{label}: secuencia/calidad inválida cerca del par {line_number}")
                parsed.append((header[1:], seq, quality, mate))
            key1 = _mate_key(parsed[0][0], 1)
            key2 = _mate_key(parsed[1][0], 2)
            if key1 != key2:
                raise ValueError(f"{label}: IDs de mates no coinciden en el par {line_number}")
            for item, stats in zip(parsed, (stats1, stats2)):
                try:
                    stats.add(item[1], item[2])
                except ValueError as exc:
                    raise ValueError(f"{label}, par {line_number}: {exc}") from exc
    if not stats1.records:
        raise ValueError(f"{label}: FASTQ pareados sin registros")
    return stats1, stats2


def _add_file_report(reports, label, path, stats, format_name):
    report = stats.report(path, format_name)
    if report["bytes"] <= 0:
        raise ValueError(f"{path}: archivo vacío")
    reports[label] = report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--illumina-r1", help="FASTQ R1 (gz o plano)")
    parser.add_argument("--illumina-r2", help="FASTQ R2 (gz o plano)")
    parser.add_argument("--hic-r1", help="FASTQ Hi-C R1 (gz o plano)")
    parser.add_argument("--hic-r2", help="FASTQ Hi-C R2 (gz o plano)")
    parser.add_argument("--ont", help="FASTA ONT (gz o plano)")
    parser.add_argument("--json-out", help="guardar el resumen JSON en un archivo nuevo")
    args = parser.parse_args()
    if bool(args.illumina_r1) != bool(args.illumina_r2):
        parser.error("--illumina-r1 y --illumina-r2 deben indicarse juntos")
    if bool(args.hic_r1) != bool(args.hic_r2):
        parser.error("--hic-r1 y --hic-r2 deben indicarse juntos")
    if not any((args.illumina_r1, args.hic_r1, args.ont)):
        parser.error("indica al menos una fuente de lecturas")
    reports = {}
    try:
        if args.illumina_r1:
            first, second = validate_pair(args.illumina_r1, args.illumina_r2, "Illumina")
            _add_file_report(reports, "illumina_r1", args.illumina_r1, first, "FASTQ")
            _add_file_report(reports, "illumina_r2", args.illumina_r2, second, "FASTQ")
        if args.hic_r1:
            first, second = validate_pair(args.hic_r1, args.hic_r2, "Hi-C")
            _add_file_report(reports, "hic_r1", args.hic_r1, first, "FASTQ")
            _add_file_report(reports, "hic_r2", args.hic_r2, second, "FASTQ")
        if args.ont:
            _add_file_report(reports, "ont", args.ont, validate_fasta(args.ont), "FASTA")
    except (OSError, EOFError, UnicodeError, gzip.BadGzipFile, ValueError) as exc:
        parser.error(f"validación fallida: {exc}")
    output = json.dumps({"estado": "valido", "archivos": reports}, ensure_ascii=False, indent=2)
    if args.json_out:
        try:
            with Path(args.json_out).open("x", encoding="utf-8") as handle:
                handle.write(output + "\n")
        except OSError as exc:
            parser.error(f"no se pudo crear el reporte sin sobrescribir: {exc}")
    print(output)


if __name__ == "__main__":
    main()

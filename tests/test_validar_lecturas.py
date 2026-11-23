import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validar_lecturas.py"


class ValidateReadsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)

    def write_gzip(self, name, content):
        path = self.path / name
        with gzip.open(path, "wt", encoding="ascii") as handle:
            handle.write(content)
        return path

    def run_cli(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            cwd=self.path,
            env=os.environ.copy(),
            text=True,
            capture_output=True,
            timeout=30,
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def test_validates_gzip_pairs_and_multiline_fasta_without_exposing_reads(self):
        illumina_r1 = self.write_gzip(
            "r1.fastq.gz",
            "@readA 1:N:0:1\nACGTN\n+\nIIIII\n@readB 1:N:0:1\nGGCC\n+\nIIII\n",
        )
        illumina_r2 = self.write_gzip(
            "r2.fastq.gz",
            "@readA 2:N:0:1\nTTGCA\n+\nIIIII\n@readB 2:N:0:1\nATAT\n+\nIIII\n",
        )
        hic_r1 = self.write_gzip("hic1.fastq.gz", "@hic/1\nACGT\n+\nIIII\n")
        hic_r2 = self.write_gzip("hic2.fastq.gz", "@hic/2\nTGCA\n+\nIIII\n")
        ont = self.write_gzip("ont.fasta.gz", ">ont1 run\nACGT\nNN\n>ont2\nGGCC\n")
        report_path = self.path / "preflight.json"

        result = self.run_cli(
            "--illumina-r1", illumina_r1,
            "--illumina-r2", illumina_r2,
            "--hic-r1", hic_r1,
            "--hic-r2", hic_r2,
            "--ont", ont,
            "--json-out", report_path,
        )

        report = json.loads(result.stdout)
        self.assertEqual(report["estado"], "valido")
        self.assertEqual(report["archivos"]["illumina_r1"]["registros"], 2)
        self.assertEqual(report["archivos"]["illumina_r1"]["bases"], 9)
        self.assertEqual(report["archivos"]["illumina_r1"]["longitud_minima"], 4)
        self.assertEqual(report["archivos"]["illumina_r1"]["longitud_maxima"], 5)
        self.assertEqual(report["archivos"]["ont"]["registros"], 2)
        self.assertEqual(report["archivos"]["ont"]["bases"], 10)
        self.assertNotIn("readA", result.stdout)
        self.assertNotIn("ACGTN", result.stdout)
        self.assertEqual(json.loads(report_path.read_text(encoding="utf-8")), report)

    def test_rejects_mismatched_mates_and_does_not_overwrite_report(self):
        first = self.write_gzip("r1.fastq.gz", "@a/1\nACGT\n+\nIIII\n")
        second = self.write_gzip("r2.fastq.gz", "@b/2\nACGT\n+\nIIII\n")
        report = self.path / "existing.json"
        report.write_text("keep", encoding="utf-8")

        result = self.run_cli(
            "--illumina-r1", first,
            "--illumina-r2", second,
            "--json-out", report,
            success=False,
        )
        self.assertIn("IDs de mates no coinciden", result.stderr)
        self.assertEqual(report.read_text(encoding="utf-8"), "keep")

    def test_rejects_invalid_fastq_and_corrupt_gzip(self):
        bad_quality = self.write_gzip("bad.fastq.gz", "@a\nACGT\n+\nIII\n")
        result = self.run_cli("--illumina-r1", bad_quality, "--illumina-r2",
                              bad_quality, success=False)
        self.assertIn("secuencia/calidad", result.stderr)

        corrupt = self.path / "corrupt.fastq.gz"
        corrupt.write_bytes(b"not a gzip file")
        result = self.run_cli("--ont", corrupt, success=False)
        self.assertIn("validación fallida", result.stderr)

    def test_rejects_invalid_sequence_alphabet(self):
        ont = self.write_gzip("ont.fasta.gz", ">a\nACGTX\n")
        result = self.run_cli("--ont", ont, success=False)
        self.assertIn("símbolos no IUPAC", result.stderr)


if __name__ == "__main__":
    unittest.main()

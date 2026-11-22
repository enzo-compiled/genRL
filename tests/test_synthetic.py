import tempfile
import unittest
from pathlib import Path

from genrl.prototypes.synthetic.genome import random_genome
from genrl.prototypes.synthetic.reads import reverse_complement, simulate_reads, write_fasta, write_truth


class SyntheticTest(unittest.TestCase):
    def test_genome_is_deterministic_and_has_repeats(self):
        a, intervals = random_genome(2000, 1, repeat_length=100, repeat_copies=3)
        b, _ = random_genome(2000, 1, repeat_length=100, repeat_copies=3)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 2000)
        self.assertEqual(len(intervals), 3)
        self.assertEqual(len({a[s:e] for s, e in intervals}), 1)

    def test_genome_invalid_parameters(self):
        with self.assertRaises(ValueError):
            random_genome(0, 1)
        with self.assertRaises(ValueError):
            random_genome(100, 1, repeat_length=40, repeat_copies=2)

    def test_multiple_repeat_families(self):
        genome, intervals = random_genome(1200, 9, repeat_length=40, repeat_copies=3,
                                          repeat_families=3)
        copies = [genome[start:end] for start, end in intervals]
        self.assertEqual(len(copies), 9)
        for i in range(0, 9, 3):
            self.assertEqual(len(set(copies[i:i + 3])), 1)
        self.assertEqual(len(set(copies)), 3)
        self.assertEqual((genome, intervals), random_genome(
            1200, 9, repeat_length=40, repeat_copies=3, repeat_families=3))
        with self.assertRaises(ValueError):
            random_genome(100, 1, repeat_length=20, repeat_copies=2, repeat_families=2)
        with self.assertRaises(ValueError):
            random_genome(100, 1, repeat_families=0)

    def test_reads_match_truth(self):
        genome, _ = random_genome(1000, 2)
        reads = simulate_reads(genome, 100, coverage=5, error_rate=0.0, seed=3)
        self.assertEqual(len(reads), 50)
        for _, seq, start, strand, errors in reads:
            expected = genome[start:start + 100]
            self.assertEqual(seq, reverse_complement(expected) if strand == "-" else expected)
            self.assertEqual(errors, 0)

    def test_errors_are_counted(self):
        genome, _ = random_genome(1000, 2)
        for _, seq, start, strand, errors in simulate_reads(genome, 100, 5, 0.1, 4):
            if strand == "-":
                seq = reverse_complement(seq)
            ref = genome[start:start + 100]
            self.assertEqual(sum(x != y for x, y in zip(seq, ref)), errors)

    def test_files(self):
        genome, _ = random_genome(500, 5)
        reads = simulate_reads(genome, 50, 2, 0.0, 6)
        with tempfile.TemporaryDirectory() as tmp:
            fasta, truth = Path(tmp, "r.fasta"), Path(tmp, "r.tsv")
            write_fasta(fasta, [(r[0], r[1]) for r in reads])
            write_truth(truth, reads)
            self.assertEqual(fasta.read_text().count(">"), len(reads))
            self.assertEqual(len(truth.read_text().splitlines()), len(reads) + 1)


if __name__ == "__main__":
    unittest.main()

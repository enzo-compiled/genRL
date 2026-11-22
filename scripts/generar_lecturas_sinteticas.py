"""Genera lecturas sinteticas para probar el grafo."""

from pathlib import Path

from genrl.prototypes.synthetic.genome import random_genome
from genrl.prototypes.synthetic.reads import simulate_reads, write_fasta

genoma, _ = random_genome(5000, 1, repeat_length=200, repeat_copies=3)
lecturas = [l for l in simulate_reads(genoma, 100, 40, 0.005, 1) if l[3] == "+"]

Path("data/synthetic").mkdir(parents=True, exist_ok=True)
write_fasta("data/synthetic/lecturas.fa", [(l[0], l[1]) for l in lecturas])
print(f"{len(lecturas)} lecturas guardadas")
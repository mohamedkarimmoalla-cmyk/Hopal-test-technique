import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ["scripts/tache1_nettoyage.py"],
    ["scripts/tache2_modele_reference.py"],
    ["scripts/tache3_benchmark_llm.py", *sys.argv[1:]],
]

for step in STEPS:
    print(f"\n===== {step[0]} =====", flush=True)
    subprocess.run([sys.executable, str(ROOT / step[0]), *step[1:]], cwd=ROOT, check=True)

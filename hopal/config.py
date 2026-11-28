from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "urgences_journal.csv"
RESULTS = ROOT / "resultats"
CLEAN_CSV = RESULTS / "journal_nettoye.csv"
CLEAN_XES = RESULTS / "journal_nettoye.xes"
ANOMALIES_CSV = RESULTS / "anomalies.csv"
STATS_JSON = RESULTS / "statistiques.json"
REFERENCE_TREE = RESULTS / "modele_reference.txt"
REFERENCE_PNG = RESULTS / "modele_reference.png"
REFERENCE_BPMN_PNG = RESULTS / "modele_reference_bpmn.png"
REFERENCE_METRICS = RESULTS / "modele_reference_metriques.json"
LLM_DIR = RESULTS / "llm"
COMPARISON_CSV = RESULTS / "comparaison_llm.csv"

CASE = "case:concept:name"
ACT = "concept:name"
TS = "time:timestamp"
RES = "org:resource"
CCMU = "case:ccmu"

UNKNOWN_RESOURCE = "INCONNUE"

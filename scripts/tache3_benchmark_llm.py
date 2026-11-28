import _chemin

import argparse
import json

from hopal import config as C
from hopal.cleaning import load_clean
from hopal.llm_clients import DEFAULT_BENCHMARK, PRESETS, api_key_for, load_dotenv, preset
from hopal.llm_pipeline import comparison_tables, generate_model, load_results, save_result
from hopal.reporting import write_llm_report


def main():
    parser = argparse.ArgumentParser(description="Interroge plusieurs LLM et compare leurs modèles au modèle de référence.")
    parser.add_argument("--llm", nargs="+", default=DEFAULT_BENCHMARK,
                        help="LLM à interroger, parmi : " + ", ".join(p.nom for p in PRESETS))
    parser.add_argument("--executions", type=int, default=3, help="nombre d'exécutions par LLM")
    parser.add_argument("--tentatives", type=int, default=3, help="tentatives de correction maximum")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--rapport-seul", action="store_true", help="recalcule seulement le tableau à partir des réponses déjà enregistrées")
    args = parser.parse_args()

    load_dotenv()
    if not C.CLEAN_CSV.exists() or not C.REFERENCE_METRICS.exists():
        raise SystemExit("Lancer d'abord scripts/tache1_nettoyage.py puis scripts/tache2_modele_reference.py")
    log_df = load_clean()
    ref = json.loads(C.REFERENCE_METRICS.read_text(encoding="utf-8"))

    if not args.rapport_seul:
        for name in args.llm:
            spec = preset(name)
            key = api_key_for(spec)
            if spec.fournisseur != "ollama" and not key:
                print(f"[{name}] ignoré : variable {spec.cle_env} absente (voir .env.exemple)")
                continue
            for run in range(1, args.executions + 1):
                print(f"[{name}] exécution {run}/{args.executions} ...", flush=True)
                result, _ = generate_model(spec, log_df, api_key=key, max_attempts=args.tentatives,
                                           temperature=args.temperature, run=run)
                path = save_result(result)
                m = result["metriques"] or {}
                print(f"    statut={result['statut']} tentatives={result['nb_tentatives']} "
                      f"erreurs={result['nb_erreurs_total']} fitness={m.get('fitness_alignements')} "
                      f"précision={m.get('precision_alignements')} F1={m.get('f1')} → {path.name}")

    results = load_results()
    detail, summary = comparison_tables(results, ref["metriques"], ref["arbre"])
    detail.to_csv(C.COMPARISON_CSV, sep=";", index=False, encoding="utf-8")
    report_path = write_llm_report(summary, detail)
    print()
    print(summary.to_string(index=False))
    print(f"\nFichiers écrits : {C.COMPARISON_CSV.name}, {report_path.name}")


if __name__ == "__main__":
    main()

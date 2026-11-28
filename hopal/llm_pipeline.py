import json
import re
import unicodedata
from dataclasses import asdict
from datetime import datetime

import pandas as pd

from hopal import config as C
from hopal.llm_clients import LLMError, chat
from hopal.models import evaluate_tree, tree_to_string
from hopal.prompting import build_messages, feedback_message
from hopal.validation import validate_response


def generate_model(spec, log_df, api_key="", max_attempts=3, temperature=0.0,
                   max_variants=None, include_dfg=True, few_shot=True, run=1, callback=None):
    activities = sorted(log_df[C.ACT].unique())
    messages = build_messages(log_df, max_variants=max_variants, include_dfg=include_dfg, few_shot=few_shot)
    result = {
        "llm": spec.nom,
        "fournisseur": spec.fournisseur,
        "modele": spec.modele,
        "famille": spec.famille,
        "taille": spec.taille,
        "execution": run,
        "date": datetime.now().isoformat(timespec="seconds"),
        "parametres": {
            "temperature": temperature, "tentatives_max": max_attempts,
            "variantes_max": max_variants, "dfg": include_dfg, "few_shot": few_shot,
        },
        "prompt": [dict(m) for m in messages],
        "tentatives": [],
        "statut": "échec",
        "arbre": None,
        "metriques": None,
    }
    tree = None
    for attempt in range(1, max_attempts + 1):
        entry = {"tentative": attempt}
        try:
            content, usage = chat(spec, messages, api_key=api_key, temperature=temperature)
        except LLMError as e:
            entry.update({"erreur_api": str(e), "erreurs": [{"type": "api", "message": str(e)}], "avertissements": []})
            result["tentatives"].append(entry)
            if callback:
                callback(entry)
            break
        cand, text, errors, warnings = validate_response(content, activities)
        entry.update({"reponse": content, "arbre_extrait": text, "erreurs": errors,
                      "avertissements": warnings, **usage})
        result["tentatives"].append(entry)
        if callback:
            callback(entry)
        if cand is not None:
            tree = cand
        if not errors:
            break
        if content.strip():
            messages = messages + [
                {"role": "assistant", "content": content},
                {"role": "user", "content": feedback_message(errors)},
            ]
    result["conversation"] = messages
    att = result["tentatives"]
    counts = {}
    for a in att:
        for e in a["erreurs"]:
            counts[e["type"]] = counts.get(e["type"], 0) + 1
    last_errors = att[-1]["erreurs"] if att else []
    result["erreurs_par_type"] = counts
    result["nb_erreurs_total"] = sum(counts.values())
    result["nb_tentatives"] = len(att)
    result["valide_premier_coup"] = bool(att) and not att[0]["erreurs"]
    result["erreurs_finales"] = last_errors
    result["latence_totale_s"] = round(sum(a.get("latence_s") or 0 for a in att), 2)
    result["tokens_total"] = sum((a.get("tokens_entree") or 0) + (a.get("tokens_sortie") or 0) for a in att)
    if tree is not None:
        result["arbre"] = tree_to_string(tree)
        result["metriques"] = evaluate_tree(tree, log_df, activities)
        result["statut"] = "valide" if not last_errors else "évalué avec erreurs"
    return result, tree


def slug(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def save_result(result, directory=C.LLM_DIR):
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    base = directory / f"{slug(result['llm'])}_run{result['execution']}_{stamp}"
    base.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        f"# {result['llm']} ({result['modele']}) — exécution {result['execution']}",
        "",
        f"- Date : {result['date']}",
        f"- Statut : {result['statut']}",
        f"- Tentatives : {result['nb_tentatives']}, erreurs : {result['nb_erreurs_total']} {result['erreurs_par_type']}",
        "",
        "## Arbre retenu",
        "",
        "```",
        str(result["arbre"]),
        "```",
        "",
        "## Métriques",
        "",
        "```json",
        json.dumps(result["metriques"], ensure_ascii=False, indent=2),
        "```",
    ]
    for a in result["tentatives"]:
        lines += ["", f"## Tentative {a['tentative']}", ""]
        if a.get("erreurs"):
            lines += [f"- {e['type']} : {e['message']}" for e in a["erreurs"]]
            lines.append("")
        lines += ["Réponse brute :", "", "````", str(a.get("reponse", a.get("erreur_api", ""))), "````"]
    base.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    return base.with_suffix(".json")


def load_results(directory=C.LLM_DIR):
    out = []
    for p in sorted(directory.glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return out


METRIC_COLS = [
    "fitness_alignements", "precision_alignements", "f1", "traces_parfaitement_conformes",
    "fitness_token_replay", "precision_token_replay", "generalisation", "simplicite", "noeuds_arbre",
]


def result_row(r):
    m = r.get("metriques") or {}
    row = {
        "LLM": r["llm"], "modèle": r["modele"], "exécution": r.get("execution", 1),
        "statut": r["statut"], "tentatives": r["nb_tentatives"],
        "valide 1er coup": r["valide_premier_coup"], "erreurs": r["nb_erreurs_total"],
        "erreurs syntaxe": r["erreurs_par_type"].get("syntaxe", 0) + r["erreurs_par_type"].get("format", 0),
        "activités inventées": r["erreurs_par_type"].get("activité inventée", 0),
        "activités manquantes": r["erreurs_par_type"].get("activité manquante", 0),
        "erreurs API": r["erreurs_par_type"].get("api", 0),
        "latence (s)": r["latence_totale_s"], "tokens": r["tokens_total"],
    }
    for k in METRIC_COLS:
        row[k] = m.get(k)
    row["arbre"] = r.get("arbre")
    return row


def reference_row(ref_metrics, ref_tree):
    row = {"LLM": "Référence (Inductive Miner)", "modèle": "pm4py IM", "exécution": 1, "statut": "valide",
           "tentatives": None, "valide 1er coup": None, "erreurs": 0, "erreurs syntaxe": 0,
           "activités inventées": 0, "activités manquantes": 0, "erreurs API": 0,
           "latence (s)": None, "tokens": None}
    for k in METRIC_COLS:
        row[k] = ref_metrics.get(k)
    row["arbre"] = ref_tree
    return row


def comparison_tables(results, ref_metrics=None, ref_tree=None):
    rows = [result_row(r) for r in results]
    detail = pd.DataFrame(rows)
    if ref_metrics is not None:
        detail = pd.concat([pd.DataFrame([reference_row(ref_metrics, ref_tree)]), detail], ignore_index=True)
    if detail.empty:
        return detail, detail
    for col in ["tentatives", "erreurs", "latence (s)", "tokens"] + METRIC_COLS:
        detail[col] = pd.to_numeric(detail[col], errors="coerce")
    infra = (detail["statut"] == "échec") & (detail["erreurs API"].fillna(0) > 0)
    detail_eval = detail[~infra].copy()
    detail_eval["f1_penalise"] = detail_eval["f1"].fillna(0.0)
    num = ["fitness_alignements", "precision_alignements", "f1", "simplicite", "noeuds_arbre"]
    g = detail_eval.groupby("LLM", sort=False)
    summary = pd.DataFrame({
        "exécutions": g.size(),
        "échecs API exclus": detail[infra].groupby("LLM").size().reindex(g.size().index).fillna(0).astype(int),
        "modèles évalués": g["fitness_alignements"].count(),
        "valides 1er coup (%)": g["valide 1er coup"].apply(
            lambda s: round(100 * s.dropna().astype(bool).mean(), 1) if s.notna().any() else None),
        "erreurs / exécution": g["erreurs"].mean().round(2),
        "tentatives moy.": g["tentatives"].mean().round(2),
        "latence moy. (s)": g["latence (s)"].mean().round(2),
    })
    for c in num:
        summary[c + " (moy.)"] = g[c].mean().round(4)
    summary["f1 (moy., échec = 0)"] = g["f1_penalise"].mean().round(4)
    summary["f1 (écart-type)"] = g["f1"].std().round(4)
    summary["f1 (max)"] = g["f1"].max().round(4)
    summary = summary.reset_index()
    ref = summary[summary["LLM"].str.startswith("Référence")]
    llms = summary[~summary["LLM"].str.startswith("Référence")].sort_values(
        ["f1 (moy., échec = 0)", "f1 (moy.)", "fitness_alignements (moy.)"], ascending=False, na_position="last")
    return detail, pd.concat([ref, llms], ignore_index=True)

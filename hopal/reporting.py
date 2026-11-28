from datetime import datetime

import pandas as pd

from hopal import config as C


def _md_table(df):
    if df.empty:
        return "_aucun résultat_"
    df = df.copy().astype(object).where(pd.notna(df), "")
    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep = "|" + "|".join("---" for _ in df.columns) + "|"
    rows = ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join([head, sep] + rows)


def write_llm_report(summary, detail, path=None):
    path = path or (C.RESULTS / "resultats_llm.md")
    llms = summary[~summary["LLM"].str.startswith("Référence")]
    lines = [
        "# Résultats de la comparaison des LLM",
        "",
        f"Généré le {datetime.now().isoformat(timespec='seconds')} à partir des réponses enregistrées dans `resultats/llm/`.",
        "",
        "## Synthèse par LLM (moyenne sur les exécutions)",
        "",
        _md_table(summary),
        "",
    ]
    if not llms.empty and llms["f1 (moy., échec = 0)"].notna().any():
        best = llms.iloc[0]
        lines += [
            f"**Meilleur LLM selon le F1 moyen (fitness × précision par alignements, échec compté 0) : "
            f"{best['LLM']}** — F1 {best['f1 (moy., échec = 0)']}, fitness {best['fitness_alignements (moy.)']}, "
            f"précision {best['precision_alignements (moy.)']}.",
            "",
        ]
    cols = [c for c in detail.columns if c != "arbre"]
    lines += ["## Détail par exécution", "", _md_table(detail[cols]), "", "## Arbres produits", ""]
    for r in detail.itertuples(index=False):
        tree = f"`{r.arbre}`" if isinstance(r.arbre, str) and r.arbre else "aucun arbre obtenu"
        lines += [f"- **{r.LLM}** (exécution {getattr(r, 'exécution')}) : {tree}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path

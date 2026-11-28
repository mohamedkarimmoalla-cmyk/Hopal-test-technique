import json
import re
from dataclasses import dataclass, asdict

import pandas as pd

from hopal import config as C

ACTIVITY_MAP = {
    "Consult. médicale": "Consultation médicale",
    "Consultation medicale": "Consultation médicale",
    "Tri IAO ": "Tri IAO",
    "tri iao": "Tri IAO",
    "TRI_IAO": "Tri IAO",
    "Triage": "Tri IAO",
    "IMAGERIE": "Imagerie",
    "imagerie": "Imagerie",
    "Radiologie": "Imagerie",
    "Bio": "Biologie",
    "Prélèvement biologie": "Biologie",
}

TECHNICAL_ACTIVITIES = {"TEST_SYSTEME"}

CLOCK_DRIFTS = [
    {
        "ressource": "RADIO_2",
        "debut": "2026-01-20 00:00:00",
        "fin": "2026-01-23 00:00:00",
        "decalage_minutes": 60,
    }
]

ISO_PATTERN = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$"
FR_PATTERN = r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}$"

STAGE = {
    "Enregistrement accueil": 0,
    "Tri IAO": 1,
    "Attente box": 2,
    "Consultation médicale": 3,
    "Biologie": 4,
    "Imagerie": 4,
    "Avis spécialiste": 4,
    "Réévaluation médicale": 5,
    "Sortie domicile": 6,
    "Hospitalisation": 6,
    "Transfert autre établissement": 6,
    "Départ sans avis": 6,
}


@dataclass
class Anomaly:
    code: str
    anomalie: str
    lignes: int
    cas: int
    traitement: str
    raison: str


def load_raw(path=C.DATA_RAW):
    return pd.read_csv(path, sep=";", dtype=str, keep_default_na=False, encoding="utf-8")


def _order_violations(df):
    d = df.dropna(subset=["horodatage_dt"]).copy()
    d["etape"] = d["activite"].map(STAGE)
    d = d.sort_values(["sejour_id", "horodatage_dt", "etape"])
    bad = d.groupby("sejour_id")["etape"].apply(lambda s: not s.is_monotonic_increasing)
    return set(bad[bad].index)


def clean(raw):
    df = raw.copy()
    report = []

    mask = df["sejour_id"] != df["sejour_id"].str.strip()
    report.append(Anomaly(
        "A1", "Identifiant de séjour avec espaces parasites (ex. 'S027139 ')",
        int(mask.sum()), int(df.loc[mask, "sejour_id"].str.strip().nunique()), "correction",
        "Même séjour que l'identifiant sans espace : sans correction, un passage serait scindé en deux cas.",
    ))
    df["sejour_id"] = df["sejour_id"].str.strip()

    for col in ["activite", "ressource", "ccmu", "horodatage"]:
        df[col] = df[col].str.strip()

    mask = df["activite"].isin(TECHNICAL_ACTIVITIES)
    report.append(Anomaly(
        "A2", "Événement technique 'TEST_SYSTEME' (ressource ADMIN_SIH, sans CCMU)",
        int(mask.sum()), int(df.loc[mask, "sejour_id"].nunique()), "suppression",
        "Écriture de test du SIH, pas une activité de soin ; les autres événements de ces séjours sont conservés.",
    ))
    df = df[~mask].copy()

    raw_labels = raw["activite"]
    mask = df["activite"].isin(ACTIVITY_MAP) | raw_labels.loc[df.index].isin(ACTIVITY_MAP)
    vc = raw_labels.loc[df.index][mask].value_counts()
    detail = dict(sorted(vc.items(), key=lambda kv: (-kv[1], kv[0])))
    report.append(Anomaly(
        "A3", "Libellés d'activité non normalisés (casse, accents, abréviations, espaces, synonymes) : "
        + ", ".join(f"'{k}' ({v})" for k, v in detail.items()),
        int(mask.sum()), int(df.loc[mask, "sejour_id"].nunique()), "correction",
        "Mêmes activités sous des libellés différents (même ressource, jamais présentes deux fois dans un séjour) ; "
        "sans correction, chaque libellé deviendrait une activité distincte.",
    ))
    df["activite"] = df["activite"].replace(ACTIVITY_MAP)

    iso = df["horodatage"].str.match(ISO_PATTERN)
    fr = df["horodatage"].str.match(FR_PATTERN)
    empty = df["horodatage"] == ""
    other = ~(iso | fr | empty)
    if other.any():
        raise ValueError(f"Format d'horodatage inattendu : {df.loc[other, 'horodatage'].unique()[:5]}")
    df["horodatage_dt"] = pd.NaT
    df.loc[iso, "horodatage_dt"] = pd.to_datetime(df.loc[iso, "horodatage"], format="%Y-%m-%d %H:%M:%S")
    df.loc[fr, "horodatage_dt"] = pd.to_datetime(df.loc[fr, "horodatage"], format="%d/%m/%Y %H:%M")
    df["horodatage_dt"] = pd.to_datetime(df["horodatage_dt"])
    report.append(Anomaly(
        "A4", "Horodatage au format français 'JJ/MM/AAAA HH:MM' (sans secondes)",
        int(fr.sum()), int(df.loc[fr, "sejour_id"].nunique()), "correction",
        "Converti au format ISO (secondes à 00). Les jours vont jusqu'à 31 et les mois sont 01-02, "
        "donc l'ordre jour/mois est sans ambiguïté et cohérent avec la période du journal.",
    ))

    key = ["sejour_id", "activite", "horodatage_dt"]
    exact = df.duplicated(subset=key + ["ressource", "ccmu"], keep="first")
    df["_vides"] = (df["ressource"] == "").astype(int) + (df["ccmu"] == "").astype(int)
    df = df.sort_values("_vides", kind="stable")
    mask = df.duplicated(subset=key, keep="first")
    partial = int(mask.sum() - exact.sum())
    for col in ["ressource", "ccmu"]:
        filled = df[df[col] != ""].groupby(key, dropna=False)[col].first()
        idx = pd.MultiIndex.from_frame(df[key])
        fill = pd.Series(filled.reindex(idx).values, index=df.index)
        need = (df[col] == "") & fill.notna()
        df.loc[need, col] = fill[need]
    report.append(Anomaly(
        "A5", "Doublons : même séjour, même activité, même horodatage "
        f"({int(exact.sum())} doublons stricts, {partial} ne différant que par une ressource ou une CCMU vide)",
        int(mask.sum()), int(df.loc[mask, "sejour_id"].nunique()), "suppression",
        "Double enregistrement d'un même événement ; une seule occurrence est gardée (la plus complète) "
        "pour ne pas créer de répétitions artificielles d'activités.",
    ))
    df = df[~mask].drop(columns="_vides").sort_index().copy()

    before = _order_violations(df)
    shifted = pd.Series(False, index=df.index)
    for drift in CLOCK_DRIFTS:
        m = (
            (df["ressource"] == drift["ressource"])
            & (df["horodatage_dt"] >= pd.Timestamp(drift["debut"]))
            & (df["horodatage_dt"] < pd.Timestamp(drift["fin"]))
        )
        df.loc[m, "horodatage_dt"] = df.loc[m, "horodatage_dt"] - pd.Timedelta(minutes=drift["decalage_minutes"])
        shifted |= m
    after = _order_violations(df)
    report.append(Anomaly(
        "A6", "Décalage d'horloge de +1 h sur le poste RADIO_2 du 20/01 au 22/01/2026 inclus",
        int(shifted.sum()), int(df.loc[shifted, "sejour_id"].nunique()), "correction",
        f"Sur cette période, l'imagerie RADIO_2 est souvent datée après la réévaluation ou la sortie "
        f"(séjours avec ordre incohérent : {len(before)} avant correction, {len(after)} après). "
        "Le délai consultation → imagerie y est d'au moins 86 min contre 9 min ailleurs, ce qui signe un décalage fixe "
        "de 60 min sur toutes les écritures du poste ; RADIO_1 n'est pas touché. On retire 1 h.",
    ))

    mask = df["horodatage_dt"].isna()
    cases = set(df.loc[mask, "sejour_id"])
    case_rows = df["sejour_id"].isin(cases)
    report.append(Anomaly(
        "A7", "Horodatage manquant",
        int(mask.sum()), len(cases), "suppression (des séjours concernés)",
        "Un événement sans date ne peut pas être placé dans la trace. Le supprimer seul créerait de fausses variantes "
        "(ex. séjour sans enregistrement ni sortie) qui biaiseraient la découverte ; inventer une date fausserait les durées. "
        f"Les {len(cases)} séjours concernés ({int(case_rows.sum())} lignes au total) sont retirés.",
    ))
    df = df[~case_rows].copy()

    mask = df["ressource"] == ""
    by_activity = (
        df[~mask].groupby("activite")["ressource"].agg(lambda s: sorted(set(s)))
    )
    unique_res = {a: r[0] for a, r in by_activity.items() if len(r) == 1}
    fillable = mask & df["activite"].isin(unique_res)
    n_fill, n_unknown = int(fillable.sum()), int((mask & ~fillable).sum())
    df.loc[fillable, "ressource"] = df.loc[fillable, "activite"].map(unique_res)
    df.loc[df["ressource"] == "", "ressource"] = C.UNKNOWN_RESOURCE
    report.append(Anomaly(
        "A8", "Ressource manquante",
        int(mask.sum()), int(df.loc[mask, "sejour_id"].nunique()), "correction / conservation",
        f"{n_fill} lignes complétées car l'activité n'est réalisée que par une seule ressource "
        f"({', '.join(f'{a} → {r}' for a, r in sorted(unique_res.items()))}). "
        f"{n_unknown} lignes conservées avec la valeur '{C.UNKNOWN_RESOURCE}' (plusieurs ressources possibles) : "
        "la ressource n'est pas nécessaire à la découverte du flux.",
    ))

    mask = df["ccmu"] == ""
    case_ccmu = df[~mask].groupby("sejour_id")["ccmu"].agg(lambda s: s.mode().iloc[0])
    multi = df[~mask].groupby("sejour_id")["ccmu"].nunique()
    df.loc[mask, "ccmu"] = df.loc[mask, "sejour_id"].map(case_ccmu)
    report.append(Anomaly(
        "A9", "CCMU manquant",
        int(mask.sum()), int(df.loc[mask, "sejour_id"].nunique()), "correction",
        f"La CCMU est un attribut du séjour, constant sur tous ses événements ({int((multi > 1).sum())} séjour avec "
        "des valeurs contradictoires). La valeur manquante est reprise des autres événements du même séjour.",
    ))
    if df["ccmu"].eq("").any() or df["ccmu"].isna().any():
        raise ValueError("CCMU non imputable")

    remaining = _order_violations(df)
    if remaining:
        raise ValueError(f"Ordre incohérent restant : {sorted(remaining)[:10]}")

    df["_etape"] = df["activite"].map(STAGE)
    df = df.sort_values(["sejour_id", "horodatage_dt", "_etape"]).reset_index(drop=True)
    clean_df = pd.DataFrame({
        C.CASE: df["sejour_id"],
        C.ACT: df["activite"],
        C.TS: df["horodatage_dt"],
        C.RES: df["ressource"],
        C.CCMU: df["ccmu"].astype(int),
    })
    return clean_df, pd.DataFrame([asdict(a) for a in report])


def descriptive_stats(log_df):
    g = log_df.groupby(C.CASE)
    variants = g[C.ACT].agg(tuple)
    dur_h = (g[C.TS].max() - g[C.TS].min()).dt.total_seconds() / 3600
    vc = variants.value_counts()
    ccmu = g[C.CCMU].first()
    last = g[C.ACT].last()
    stats = {
        "evenements": int(len(log_df)),
        "cas": int(log_df[C.CASE].nunique()),
        "activites": int(log_df[C.ACT].nunique()),
        "liste_activites": log_df[C.ACT].value_counts().to_dict(),
        "variantes": int(len(vc)),
        "part_cas_top10_variantes": round(float(vc.head(10).sum() / vc.sum()), 4),
        "ressources": int(log_df[C.RES].nunique()),
        "periode": [str(log_df[C.TS].min()), str(log_df[C.TS].max())],
        "evenements_par_cas": {
            "moyenne": round(float(g.size().mean()), 2),
            "min": int(g.size().min()),
            "max": int(g.size().max()),
        },
        "duree_sejour_heures": {
            "moyenne": round(float(dur_h.mean()), 2),
            "ecart_type": round(float(dur_h.std()), 2),
            "min": round(float(dur_h.min()), 2),
            "q1": round(float(dur_h.quantile(0.25)), 2),
            "mediane": round(float(dur_h.median()), 2),
            "q3": round(float(dur_h.quantile(0.75)), 2),
            "p95": round(float(dur_h.quantile(0.95)), 2),
            "max": round(float(dur_h.max()), 2),
        },
        "duree_mediane_par_ccmu_heures": {
            str(k): round(float(v), 2) for k, v in dur_h.groupby(ccmu).median().items()
        },
        "duree_mediane_par_issue_heures": {
            k: round(float(v), 2) for k, v in dur_h.groupby(last).median().items()
        },
        "repartition_ccmu": {str(k): int(v) for k, v in ccmu.value_counts().sort_index().items()},
        "repartition_issue": {k: int(v) for k, v in last.value_counts().items()},
        "top_variantes": [
            {"variante": " → ".join(v), "cas": int(n), "part": round(float(n / vc.sum()), 4)}
            for v, n in vc.head(10).items()
        ],
    }
    return stats


def save_outputs(clean_df, report, stats):
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    out = clean_df.copy()
    out[C.TS] = out[C.TS].dt.strftime("%Y-%m-%d %H:%M:%S")
    out.to_csv(C.CLEAN_CSV, sep=";", index=False, encoding="utf-8")
    report.to_csv(C.ANOMALIES_CSV, sep=";", index=False, encoding="utf-8")
    C.STATS_JSON.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")


def load_clean(path=C.CLEAN_CSV):
    df = pd.read_csv(path, sep=";", dtype={C.CASE: str, C.ACT: str, C.RES: str, C.CCMU: int})
    df[C.TS] = pd.to_datetime(df[C.TS], format="%Y-%m-%d %H:%M:%S")
    return df

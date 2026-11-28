import _chemin

import pm4py

from hopal import config as C
from hopal.cleaning import clean, descriptive_stats, load_raw, save_outputs


def main():
    raw = load_raw()
    print(f"Fichier brut : {len(raw)} lignes, {raw['sejour_id'].nunique()} identifiants de séjour bruts")
    log_df, report = clean(raw)
    stats = descriptive_stats(log_df)
    save_outputs(log_df, report, stats)
    pm4py.write_xes(log_df, str(C.CLEAN_XES), case_id_key=C.CASE)

    print("\nAnomalies et traitements")
    for _, a in report.iterrows():
        print(f"  {a['code']} | {a['lignes']:>4} lignes | {a['cas']:>4} cas | {a['traitement']:<36} | {a['anomalie']}")
    print("\nStatistiques descriptives du journal nettoyé")
    print(f"  événements          : {stats['evenements']}")
    print(f"  cas                 : {stats['cas']}")
    print(f"  activités           : {stats['activites']}")
    print(f"  variantes           : {stats['variantes']}")
    print(f"  période             : {stats['periode'][0]} → {stats['periode'][1]}")
    d = stats["duree_sejour_heures"]
    print(f"  durée de séjour (h) : moyenne {d['moyenne']}, médiane {d['mediane']}, "
          f"Q1 {d['q1']}, Q3 {d['q3']}, min {d['min']}, max {d['max']}")
    print(f"  durée médiane par CCMU (h) : {stats['duree_mediane_par_ccmu_heures']}")
    print(f"  issues              : {stats['repartition_issue']}")
    print(f"\nFichiers écrits : {C.CLEAN_CSV.name}, {C.CLEAN_XES.name}, {C.ANOMALIES_CSV.name}, {C.STATS_JSON.name}")


if __name__ == "__main__":
    main()

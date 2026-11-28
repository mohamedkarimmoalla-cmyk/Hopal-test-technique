import _chemin

import json

from hopal import config as C
from hopal.cleaning import load_clean
from hopal.models import (discover_reference, evaluate_tree, save_bpmn_image, save_tree_image,
                          tree_to_pretty, tree_to_string)


def main():
    if not C.CLEAN_CSV.exists():
        raise SystemExit("Journal nettoyé absent : lancer d'abord scripts/tache1_nettoyage.py")
    log_df = load_clean()
    tree = discover_reference(log_df, noise_threshold=0.0)
    metrics = evaluate_tree(tree, log_df)
    variants = {}
    for nt in (0.1, 0.2):
        t = discover_reference(log_df, noise_threshold=nt)
        variants[f"IMf (seuil de bruit {nt})"] = {"arbre": tree_to_string(t), **evaluate_tree(t, log_df)}
    C.REFERENCE_TREE.write_text(tree_to_string(tree) + "\n\n" + tree_to_pretty(tree) + "\n", encoding="utf-8")
    p1 = save_tree_image(tree, C.REFERENCE_PNG)
    p2 = save_bpmn_image(tree, C.REFERENCE_BPMN_PNG)
    C.REFERENCE_METRICS.write_text(json.dumps({
        "algorithme": "Inductive Miner (pm4py, seuil de bruit 0)",
        "arbre": tree_to_string(tree),
        "metriques": metrics,
        "comparaison_seuils_de_bruit": variants,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print("Modèle de référence : Inductive Miner (seuil de bruit 0)")
    print(tree_to_string(tree))
    print("\nMétriques par rapport au journal nettoyé")
    for k in ["fitness_alignements", "traces_parfaitement_conformes", "precision_alignements", "f1",
              "fitness_token_replay", "precision_token_replay", "generalisation", "simplicite",
              "noeuds_arbre"]:
        print(f"  {k:32s} {metrics[k]}")
    for name, v in variants.items():
        print(f"\n{name} : fitness {v['fitness_alignements']}, précision {v['precision_alignements']}, F1 {v['f1']}")
    print(f"\nFichiers écrits : {C.REFERENCE_TREE.name}, {p1.name}, {p2.name}, {C.REFERENCE_METRICS.name}")


if __name__ == "__main__":
    main()

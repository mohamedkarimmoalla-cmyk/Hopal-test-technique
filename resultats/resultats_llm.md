# Résultats de la comparaison des LLM

Généré le 2026-11-28T10:48:36 à partir des réponses enregistrées dans `resultats/llm/`.

## Synthèse par LLM (moyenne sur les exécutions)

| LLM | exécutions | échecs API exclus | modèles évalués | valides 1er coup (%) | erreurs / exécution | tentatives moy. | latence moy. (s) | fitness_alignements (moy.) | precision_alignements (moy.) | f1 (moy.) | simplicite (moy.) | noeuds_arbre (moy.) | f1 (moy., échec = 0) | f1 (écart-type) | f1 (max) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Référence (Inductive Miner) | 1 | 0 | 1 |  | 0.0 |  |  | 1.0 | 0.9431 | 0.9707 | 0.6667 | 28.0 | 0.9707 |  | 0.9707 |

## Détail par exécution

| LLM | modèle | exécution | statut | tentatives | valide 1er coup | erreurs | erreurs syntaxe | activités inventées | activités manquantes | erreurs API | latence (s) | tokens | fitness_alignements | precision_alignements | f1 | traces_parfaitement_conformes | fitness_token_replay | precision_token_replay | generalisation | simplicite | noeuds_arbre |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Référence (Inductive Miner) | pm4py IM | 1 | valide |  |  | 0 | 0 | 0 | 0 | 0 |  |  | 1.0 | 0.9431 | 0.9707 | 1.0 | 1.0 | 0.9431 | 0.9518 | 0.6667 | 28 |

## Arbres produits

- **Référence (Inductive Miner)** (exécution 1) : `->( 'Enregistrement accueil', 'Tri IAO', 'Attente box', X( 'Départ sans avis', ->( 'Consultation médicale', X( tau, ->( X( tau, +( X( tau, 'Biologie' ), X( tau, 'Imagerie' ) ) ), X( tau, 'Avis spécialiste' ), 'Réévaluation médicale' ) ), X( 'Hospitalisation', 'Transfert autre établissement', 'Sortie domicile' ) ) ) )`

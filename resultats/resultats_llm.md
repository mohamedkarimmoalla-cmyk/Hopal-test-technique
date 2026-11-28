# Résultats de la comparaison des LLM

Généré le 2026-11-28T12:02:31 à partir des réponses enregistrées dans `resultats/llm/`.

## Synthèse par LLM (moyenne sur les exécutions)

| LLM | exécutions | échecs API exclus | modèles évalués | valides 1er coup (%) | erreurs / exécution | tentatives moy. | latence moy. (s) | fitness_alignements (moy.) | precision_alignements (moy.) | f1 (moy.) | simplicite (moy.) | noeuds_arbre (moy.) | f1 (moy., échec = 0) | f1 (écart-type) | f1 (max) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Référence (Inductive Miner) | 1 | 0 | 1 |  | 0.0 |  |  | 1.0 | 0.9431 | 0.9707 | 0.6667 | 28.0 | 0.9707 |  | 0.9707 |
| GPT-OSS 120B | 3 | 0 | 3 | 100.0 | 0.0 | 1.0 | 11.92 | 1.0 | 0.8913 | 0.9409 | 0.6562 | 29.3333 | 0.9409 | 0.0516 | 0.9707 |
| Qwen 3.8 27B | 3 | 0 | 3 | 100.0 | 0.0 | 1.0 | 1.02 | 0.9037 | 0.9349 | 0.9173 | 0.7262 | 19.6667 | 0.9173 | 0.0098 | 0.9229 |
| GPT-OSS 20B | 3 | 0 | 0 | 0.0 | 3.0 | 3.0 | 126.88 |  |  |  |  |  | 0.0 |  |  |

**Meilleur LLM selon le F1 moyen (fitness × précision par alignements, échec compté 0) : GPT-OSS 120B** — F1 0.9409, fitness 1.0, précision 0.8913.

## Détail par exécution

| LLM | modèle | exécution | statut | tentatives | valide 1er coup | erreurs | erreurs syntaxe | activités inventées | activités manquantes | erreurs API | latence (s) | tokens | fitness_alignements | precision_alignements | f1 | traces_parfaitement_conformes | fitness_token_replay | precision_token_replay | generalisation | simplicite | noeuds_arbre |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Référence (Inductive Miner) | pm4py IM | 1 | valide |  |  | 0 | 0 | 0 | 0 | 0 |  |  | 1.0 | 0.9431 | 0.9707 | 1.0 | 1.0 | 0.9431 | 0.9518 | 0.6667 | 28.0 |
| Gemini 2.5 Flash | gemini-2.5-flash | 1 | échec | 1.0 | False | 1 | 0 | 0 | 0 | 1 | 0.0 | 0.0 |  |  |  |  |  |  |  |  |  |
| Gemini 2.5 Flash | gemini-2.5-flash | 2 | échec | 1.0 | False | 1 | 0 | 0 | 0 | 1 | 0.0 | 0.0 |  |  |  |  |  |  |  |  |  |
| Gemini 2.5 Flash | gemini-2.5-flash | 3 | échec | 1.0 | False | 1 | 0 | 0 | 0 | 1 | 0.0 | 0.0 |  |  |  |  |  |  |  |  |  |
| GPT-OSS 120B | openai/gpt-oss-120b | 1 | valide | 1.0 | True | 0 | 0 | 0 | 0 | 0 | 4.98 | 6055.0 | 1.0 | 0.9431 | 0.9707 | 1.0 | 1.0 | 0.9431 | 0.938 | 0.6471 | 31.0 |
| GPT-OSS 120B | openai/gpt-oss-120b | 2 | valide | 1.0 | True | 0 | 0 | 0 | 0 | 0 | 5.31 | 6055.0 | 1.0 | 0.9431 | 0.9707 | 1.0 | 1.0 | 0.9431 | 0.938 | 0.6471 | 31.0 |
| GPT-OSS 120B | openai/gpt-oss-120b | 3 | valide | 1.0 | True | 0 | 0 | 0 | 0 | 0 | 25.48 | 4859.0 | 1.0 | 0.7878 | 0.8813 | 1.0 | 1.0 | 0.7878 | 0.9576 | 0.6744 | 26.0 |
| GPT-OSS 20B | openai/gpt-oss-20b | 1 | échec | 3.0 | False | 3 | 3 | 0 | 0 | 0 | 79.46 | 21162.0 |  |  |  |  |  |  |  |  |  |
| GPT-OSS 20B | openai/gpt-oss-20b | 2 | échec | 3.0 | False | 3 | 3 | 0 | 0 | 0 | 143.04 | 21162.0 |  |  |  |  |  |  |  |  |  |
| GPT-OSS 20B | openai/gpt-oss-20b | 3 | échec | 3.0 | False | 3 | 3 | 0 | 0 | 0 | 158.14 | 21162.0 |  |  |  |  |  |  |  |  |  |
| Qwen 3.8 27B | qwen/qwen3.8-27b | 1 | valide | 1.0 | True | 0 | 0 | 0 | 0 | 0 | 1.19 | 2303.0 | 0.9358 | 0.9104 | 0.9229 | 0.3102 | 0.8621 | 0.9104 | 0.9503 | 0.7143 | 21.0 |
| Qwen 3.8 27B | qwen/qwen3.8-27b | 2 | valide | 1.0 | True | 0 | 0 | 0 | 0 | 0 | 0.93 | 2303.0 | 0.9358 | 0.9104 | 0.9229 | 0.3102 | 0.8621 | 0.9104 | 0.9503 | 0.7143 | 21.0 |
| Qwen 3.8 27B | qwen/qwen3.8-27b | 3 | valide | 1.0 | True | 0 | 0 | 0 | 0 | 0 | 0.95 | 2293.0 | 0.8396 | 0.9838 | 0.906 | 0.1077 | 0.8388 | 0.9838 | 0.9543 | 0.75 | 17.0 |

## Arbres produits

- **Référence (Inductive Miner)** (exécution 1) : `->( 'Enregistrement accueil', 'Tri IAO', 'Attente box', X( 'Départ sans avis', ->( 'Consultation médicale', X( tau, ->( X( tau, +( X( tau, 'Biologie' ), X( tau, 'Imagerie' ) ) ), X( tau, 'Avis spécialiste' ), 'Réévaluation médicale' ) ), X( 'Hospitalisation', 'Transfert autre établissement', 'Sortie domicile' ) ) ) )`
- **Gemini 2.5 Flash** (exécution 1) : aucun arbre obtenu
- **Gemini 2.5 Flash** (exécution 2) : aucun arbre obtenu
- **Gemini 2.5 Flash** (exécution 3) : aucun arbre obtenu
- **GPT-OSS 120B** (exécution 1) : `->( 'Enregistrement accueil', 'Tri IAO', 'Attente box', X( 'Départ sans avis', ->( 'Consultation médicale', X( 'Sortie domicile', X( 'Hospitalisation', X( 'Transfert autre établissement', ->( +( X( 'Biologie', tau ), X( 'Imagerie', tau ) ), X( 'Avis spécialiste', tau ), 'Réévaluation médicale', X( 'Sortie domicile', X( 'Hospitalisation', 'Transfert autre établissement' ) ) ) ) ) ) ) ) )`
- **GPT-OSS 120B** (exécution 2) : `->( 'Enregistrement accueil', 'Tri IAO', 'Attente box', X( 'Départ sans avis', ->( 'Consultation médicale', X( 'Sortie domicile', X( 'Hospitalisation', X( 'Transfert autre établissement', ->( +( X( 'Biologie', tau ), X( 'Imagerie', tau ) ), X( 'Avis spécialiste', tau ), 'Réévaluation médicale', X( 'Sortie domicile', X( 'Hospitalisation', 'Transfert autre établissement' ) ) ) ) ) ) ) ) )`
- **GPT-OSS 120B** (exécution 3) : `->( 'Enregistrement accueil', 'Tri IAO', 'Attente box', X( 'Départ sans avis', ->( 'Consultation médicale', +( X( 'Biologie', tau ), X( 'Imagerie', tau ) ), X( 'Avis spécialiste', tau ), X( 'Réévaluation médicale', tau ), X( 'Sortie domicile', X( 'Hospitalisation', 'Transfert autre établissement' ) ) ) ) )`
- **GPT-OSS 20B** (exécution 1) : aucun arbre obtenu
- **GPT-OSS 20B** (exécution 2) : aucun arbre obtenu
- **GPT-OSS 20B** (exécution 3) : aucun arbre obtenu
- **Qwen 3.8 27B** (exécution 1) : `->( 'Enregistrement accueil', 'Tri IAO', 'Attente box', X( 'Départ sans avis', ->( 'Consultation médicale', X( tau, +( 'Biologie', 'Imagerie', 'Avis spécialiste' ) ), X( tau, 'Réévaluation médicale' ), X( 'Sortie domicile', 'Hospitalisation', 'Transfert autre établissement' ) ) ) )`
- **Qwen 3.8 27B** (exécution 2) : `->( 'Enregistrement accueil', 'Tri IAO', 'Attente box', X( 'Départ sans avis', ->( 'Consultation médicale', X( tau, +( 'Biologie', 'Imagerie', 'Avis spécialiste' ) ), X( tau, 'Réévaluation médicale' ), X( 'Sortie domicile', 'Hospitalisation', 'Transfert autre établissement' ) ) ) )`
- **Qwen 3.8 27B** (exécution 3) : `->( 'Enregistrement accueil', 'Tri IAO', 'Attente box', X( 'Départ sans avis', ->( 'Consultation médicale', +( 'Biologie', 'Imagerie', 'Avis spécialiste' ), 'Réévaluation médicale', X( 'Sortie domicile', 'Hospitalisation', 'Transfert autre établissement' ) ) ) )`

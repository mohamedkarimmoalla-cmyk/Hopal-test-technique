# Test technique HOPAL – modèles de processus d'un service d'urgences

Dépôt du test technique : nettoyage du journal (tâche 1), modèle de référence (tâche 2), comparaison de LLM via une interface (tâche 3). L'analyse et les réponses aux questions sont dans [SYNTHESE.md](SYNTHESE.md).

## Installation

Python 3.11 ou plus récent.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

Graphviz (le programme `dot`) est seulement utile pour exporter les images PNG des modèles en ligne de commande. S'il n'est pas installé, les scripts écrivent le fichier `.gv` équivalent et l'interface affiche les modèles quand même.

## Clés d'API

Copier `.env.exemple` en `.env` et renseigner les clés des fournisseurs utilisés :

| Variable | LLM concernés | Obtention |
|---|---|---|
| `GEMINI_API_KEY` | Gemini 2.5 Flash | Google AI Studio (offre gratuite) |
| `GROQ_API_KEY` | GPT-OSS 120B, GPT-OSS 20B, Qwen 3.8 27B | console Groq (offre gratuite) |
| `MISTRAL_API_KEY` | Mistral Small | console Mistral (optionnel) |
| `OPENAI_API_KEY` | GPT-4o mini | plateforme OpenAI (optionnel) |

Les modèles locaux (Llama 3.2 3B, Qwen 2.5 7B) passent par [Ollama](https://ollama.com) et ne demandent pas de clé (`ollama pull llama3.2:3b`). Les clés peuvent aussi être saisies directement dans l'interface.

## Exécution

Tout le pipeline, du fichier brut au tableau de comparaison :

```bash
python executer_tout.py
```

Ou étape par étape :

```bash
python scripts/tache1_nettoyage.py            # tâche 1 : nettoyage, anomalies, statistiques
python scripts/tache2_modele_reference.py     # tâche 2 : Inductive Miner, fitness, précision
python scripts/tache3_benchmark_llm.py        # tâche 3 : 3 exécutions par LLM + tableau comparatif
```

Options du banc d'essai : `--llm "Gemini 2.5 Flash" "GPT-OSS 120B" "GPT-OSS 20B" "Qwen 3.8 27B"`, `--executions 3`, `--tentatives 3`, `--temperature 0`, `--rapport-seul` (recalcule le tableau à partir des réponses déjà enregistrées). Un LLM dont la clé est absente est ignoré avec un message, sans arrêter le script.

Interface :

```bash
streamlit run app.py
```

L'interface charge le journal nettoyé et affiche le modèle de référence avec ses métriques (onglet 1), interroge en direct le LLM choisi et évalue sa réponse (onglet 2), puis compare toutes les réponses enregistrées au modèle de référence dans un tableau d'indicateurs (onglet 3).

## Organisation

```
data/urgences_journal.csv          journal brut fourni
hopal/
  config.py                        chemins et noms de colonnes pm4py
  cleaning.py                      détection et traitement des anomalies, statistiques
  models.py                        Inductive Miner, conversion, métriques de conformité
  prompting.py                     construction du prompt envoyé aux LLM
  llm_clients.py                   appels aux API (Gemini, Groq, Mistral, OpenAI, Ollama, API compatible OpenAI)
  validation.py                    extraction et analyse syntaxique de l'arbre renvoyé, détection des erreurs
  llm_pipeline.py                  boucle génération → validation → correction, évaluation, tableaux
  reporting.py                     rapport Markdown des résultats LLM
scripts/                           scripts des tâches 1, 2 et 3
app.py                             interface Streamlit
resultats/
  journal_nettoye.csv / .xes       journal exploitable par pm4py
  anomalies.csv                    anomalies, lignes concernées, traitement, justification
  statistiques.json                statistiques descriptives
  modele_reference.*               modèle de référence (texte, arbre, BPMN, métriques)
  llm/                             réponses brutes de chaque LLM (JSON complet + Markdown lisible)
  comparaison_llm.csv              indicateurs par exécution
  resultats_llm.md                 tableau de synthèse par LLM
SYNTHESE.md                        démarche, résultats et conclusions
```

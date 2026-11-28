# Synthèse – test technique HOPAL

Tous les chiffres de ce document sont produits par les scripts du dépôt (`python executer_tout.py`) et se retrouvent dans `resultats/`.

## Tâche 1 – Nettoyage du journal

Le fichier brut contient 13 845 lignes et 2 040 identifiants de séjour distincts pour environ 2 000 passages annoncés : c'est le premier signe que les données ne sont pas propres. Les anomalies sont traitées dans l'ordre ci-dessous. Le nombre de lignes est compté au moment du traitement : par exemple, les ressources manquantes (277 dans le fichier brut) ne sont plus que 244 une fois les doublons et les séjours sans horodatage retirés.

| Code | Anomalie | Lignes | Séjours | Traitement | Raison |
|---|---|---:|---:|---|---|
| A1 | Identifiant de séjour suivi d'un espace (`'S027139 '`) | 40 | 40 | correction | Le même passage serait sinon scindé en deux cas (2 040 identifiants au lieu de 2 000). |
| A2 | Événement technique `TEST_SYSTEME` (ressource `ADMIN_SIH`, sans CCMU) | 13 | 12 | suppression | Écriture de test du SIH, pas une activité de soin. Le reste de ces séjours est normal et conservé. |
| A3 | Libellés d'activité non normalisés : `Consult. médicale` (77), `Consultation medicale` (76), `Bio` (50), `Triage` (46), `Prélèvement biologie` (41), `Tri IAO ` (41), `tri iao` (41), `TRI_IAO` (39), `IMAGERIE` (24), `Radiologie` (23), `imagerie` (13) | 471 | 411 | correction | Ce sont les mêmes activités : même ressource que le libellé principal (MED_x, LABO, IAO_x, RADIO_x), et un libellé et sa variante n'apparaissent jamais ensemble dans un séjour. Sans correction, on aurait 23 activités au lieu de 12. |
| A4 | Horodatage au format `JJ/MM/AAAA HH:MM` au lieu de `AAAA-MM-JJ HH:MM:SS` | 414 | 369 | correction | Conversion au format ISO, secondes à 00. Les jours vont jusqu'à 31 et les mois valent 01 ou 02 : le format jour/mois est certain et cohérent avec la période du journal. |
| A5 | Doublons (même séjour, activité et horodatage) : 263 stricts, 7 ne différant que par une ressource ou une CCMU vide | 270 | 257 | suppression | Double enregistrement d'un même événement. On garde l'occurrence la plus complète ; sinon le modèle verrait des répétitions d'activités qui n'ont pas eu lieu. |
| A6 | Horloge du poste RADIO_2 en avance d'une heure du 20 au 22 janvier 2026 | 35 | 35 | correction (−1 h) | Sur ces trois jours, l'imagerie RADIO_2 est datée après la réévaluation, voire après la sortie, dans 23 séjours. Le délai consultation → imagerie y est toujours supérieur à 86 min (minimum de 9 min le reste du temps), RADIO_1 n'est pas touché et le problème disparaît exactement hors de cette fenêtre : c'est un décalage d'horloge fixe. Après correction, plus aucun séjour n'a d'ordre incohérent. |
| A7 | Horodatage vide | 203 | 198 | suppression des séjours concernés (1 405 lignes) | Un événement sans date ne peut pas être placé dans la trace. Le supprimer seul fabriquerait des variantes fausses (séjour sans enregistrement, ou se terminant sans sortie) qui dégraderaient la découverte ; inventer une date fausserait les durées. On perd 9,9 % des séjours mais ceux qui restent sont complets. |
| A8 | Ressource vide | 244 | 231 | correction (94) / conservation (150) | Quand une activité n'est faite que par une seule ressource (Attente box → BOX, Biologie → LABO, Hospitalisation et Transfert → BED_MANAGER, Sortie domicile et Départ sans avis → SEC_SORTIE), la valeur est déduite. Sinon (médecin, IAO, radiologie…), la ligne est gardée avec `INCONNUE` : la ressource ne sert pas à la découverte du flux et supprimer la ligne casserait la trace. |
| A9 | CCMU vide | 114 | 110 | correction | La CCMU est un attribut du séjour, identique sur tous ses événements (aucun séjour n'a deux valeurs différentes). La valeur est reprise des autres événements du séjour. |

Contrôles effectués et sans anomalie : aucun horodatage hors période (5 janvier – 6 février 2026), aucune CCMU hors de 1 à 5, chaque séjour restant commence par l'enregistrement et se termine par une seule issue, aucune activité n'apparaît deux fois dans un séjour, aucun horodatage identique dans un même séjour. Les durées longues (jusqu'à 16 h) sont plausibles aux urgences et ont été conservées.

Le journal nettoyé (`resultats/journal_nettoye.csv` et `.xes`) utilise les colonnes standard de pm4py : `case:concept:name`, `concept:name`, `time:timestamp`, `org:resource`, plus `case:ccmu`.

### Statistiques descriptives

| Indicateur | Valeur |
|---|---|
| Cas (séjours) | 1 802 |
| Événements | 12 157 (4 à 9 par séjour, 6,75 en moyenne) |
| Activités | 12 |
| Variantes | 31 (les 10 plus fréquentes couvrent 78 % des cas) |
| Ressources | 21 (+ `INCONNUE`) |
| Durée de séjour | moyenne 3,51 h, médiane 3,29 h, Q1 2,26 h, Q3 4,54 h, min 0,26 h, max 16,11 h |
| Durée médiane par CCMU | 1 : 2,88 h · 2 : 3,10 h · 3 : 3,61 h · 4 : 4,19 h · 5 : 5,03 h |
| Issues | sortie domicile 1 093 · hospitalisation 533 · départ sans avis 118 · transfert 58 |

La durée augmente régulièrement avec la gravité, et les départs sans avis surviennent tôt (médiane 0,94 h, juste après l'attente en box).

Le parcours type est : Enregistrement accueil → Tri IAO → Attente box → (Départ sans avis | Consultation médicale → [examens : Biologie, Imagerie, dans un ordre quelconque, puis éventuellement Avis spécialiste → Réévaluation médicale] → Sortie domicile | Hospitalisation | Transfert).

## Tâche 2 – Modèle de référence

Algorithme : Inductive Miner de pm4py (seuil de bruit 0), choisi parce qu'il garantit un modèle bien formé (arbre de processus, donc réseau de Petri sain) et une fitness parfaite. Images : `resultats/modele_reference_bpmn.png` et `resultats/modele_reference.png`.

```
->( 'Enregistrement accueil', 'Tri IAO', 'Attente box',
    X( 'Départ sans avis',
       ->( 'Consultation médicale',
           X( tau, ->( X( tau, +( X( tau, 'Biologie' ), X( tau, 'Imagerie' ) ) ),
                       X( tau, 'Avis spécialiste' ),
                       'Réévaluation médicale' ) ),
           X( 'Hospitalisation', 'Transfert autre établissement', 'Sortie domicile' ) ) ) )
```

| Métrique | Valeur |
|---|---|
| Fitness (alignements) | 1,000 |
| Traces parfaitement rejouées | 100 % |
| Précision (alignements, ETC) | 0,943 |
| F1 (fitness, précision) | 0,971 |
| Fitness / précision (token replay) | 1,000 / 0,943 |
| Généralisation | 0,952 |
| Simplicité | 0,667 |

Le modèle rejoue tout le journal. La précision n'est pas de 1 parce qu'il autorise 34 parcours alors que 31 sont observés : les 3 en trop passent de la consultation directement à la réévaluation, sans biologie, imagerie ni avis spécialiste (la branche « examens » contient deux `tau` imbriqués qui peuvent être choisis ensemble avec l'absence d'avis). Dans le journal, une réévaluation est toujours précédée d'au moins un examen ou d'un avis. Avec un seuil de bruit de 0,1 ou 0,2 (IMf), l'arbre est un peu plus simple (26 nœuds au lieu de 28) avec les mêmes fitness et précision : le journal nettoyé ne contient donc plus de comportement rare assimilable à du bruit.

Pour la tâche 3, ce modèle sert de point de comparaison : un LLM « fidèle au journal » doit approcher une fitness de 1 sans perdre en précision.

## Tâche 3 – Comparaison de LLM

### Choix des LLM

| LLM | Famille | Taille | Accès | Raison du choix |
|---|---|---|---|---|
| Gemini 2.5 Flash | Google Gemini (propriétaire) | grand, non publié | API Google | Gemini est l'un des deux modèles évalués dans l'article de Kourani et al. ; version actuelle et accessible gratuitement. |
| GPT-OSS 120B | OpenAI GPT-OSS (poids ouverts) | 117 B (MoE) | Groq | Grand modèle à poids ouverts de la famille GPT, l'autre famille de l'article ; il pourrait être hébergé à l'hôpital, ce qui compte pour des données de santé. |
| GPT-OSS 20B | OpenAI GPT-OSS (poids ouverts) | 21 B (MoE) | Groq | Même famille et même entraînement que le précédent, six fois plus petit : l'écart entre les deux isole l'effet de la taille. |
| Qwen 3.8 27B | Alibaba Qwen (poids ouverts) | 27 B (dense) | Groq | Ajouté parce que Gemini n'a pas été accessible (voir Résultats). Autre famille, de taille proche de GPT-OSS 20B : la comparaison entre les deux isole l'effet de la famille à taille égale. |

Ce choix croise trois familles (Gemini, GPT-OSS, Qwen) et deux tailles dans une même famille. Les trois modèles à poids ouverts peuvent tourner sur un serveur local, ce qui est l'hypothèse réaliste pour un hôpital. D'autres LLM sont disponibles dans l'interface sans modifier le code : Mistral Small, GPT-4o mini, des modèles locaux via Ollama (Llama 3.2 3B, Qwen 2.5 7B) ou n'importe quelle API compatible OpenAI.

### Démarche

La démarche reprend celle de l'article ProMoAI (Kourani et al., 2024), adaptée au cas où l'entrée est un journal et non une description textuelle.

1. **Représentation intermédiaire.** Le LLM ne produit pas directement un réseau de Petri mais un arbre de processus en notation pm4py (`->`, `X`, `+`, `*`, `tau`). Comme le POWL de l'article, cette représentation est correcte par construction (pas de blocage possible) et se convertit automatiquement en réseau de Petri ou en BPMN. Les arbres de processus sont un sous-ensemble de POWL ; ils sont analysés par un parseur dédié, sans exécuter de code renvoyé par le LLM.
2. **Contenu du prompt** (visible dans l'interface) : la liste des activités avec leurs fréquences, les 31 variantes avec leur nombre de cas et les relations de succession directe. Aucun identifiant de séjour, aucune ressource, aucune date ne sont envoyés.
3. **Stratégies de prompting de l'article** : rôle d'expert, injection de connaissances (sémantique de chaque opérateur), un exemple résolu sur un autre domaine (few-shot), consignes négatives sur les erreurs fréquentes (activités renommées, guillemets doubles, boucles à trois enfants) et format de sortie imposé.
4. **Gestion des erreurs.** Chaque réponse est contrôlée : présence d'un arbre, syntaxe (avec la position de l'erreur), activités inventées (avec une suggestion si seule la casse diffère), activités manquantes. En cas d'erreur, le message d'erreur est renvoyé au LLM dans la même conversation pour qu'il corrige, jusqu'à 3 tentatives. Toutes les erreurs sont comptées par type.
5. **Évaluation.** L'arbre retenu est converti en réseau de Petri puis évalué sur le journal nettoyé avec exactement les mêmes fonctions que le modèle de référence : fitness et précision par alignements (indicateurs principaux), F1, fitness et précision par token replay, généralisation, simplicité, taille de l'arbre, plus les indicateurs propres aux LLM (erreurs, tentatives, validité du premier coup, latence, tokens).
6. **Protocole.** Température 0 et 3 exécutions par LLM, car les réponses ne sont pas parfaitement déterministes même à température 0. Le classement repose sur le F1 moyen, en comptant 0 pour une exécution qui n'aboutit à aucun modèle évaluable. Une exécution interrompue par une erreur d'API (quota, réseau) est exclue, car elle ne dit rien de la qualité du LLM.

Toutes les réponses brutes sont enregistrées dans `resultats/llm/` (un JSON complet avec le prompt, la conversation et les métriques, et un Markdown lisible par exécution). `resultats/resultats_llm.md` et `resultats/comparaison_llm.csv` contiennent les tableaux de comparaison.

### Résultats

Le tableau ci-dessous est généré par `python scripts/tache3_benchmark_llm.py`, puis recopié depuis `resultats/resultats_llm.md`.

| LLM | Exécutions | Valides au 1er coup | Erreurs / exéc. | Fitness | Précision | F1 (échec = 0) | Nœuds |
|---|---:|---:|---:|---:|---:|---:|---:|
| Référence (Inductive Miner) | – | – | 0 | 1,000 | 0,943 | 0,971 | 28 |
| Gemini 2.5 Flash | 3 (exclues) | – | – | – | – | non évalué | – |
| GPT-OSS 120B | 3 | 3 / 3 | 0 | 1,000 | 0,891 | 0,941 (σ 0,052, max 0,971) | 29,3 |
| GPT-OSS 20B | 3 | 0 / 3 | 3 | – | – | 0,000 | – |
| Qwen 3.8 27B | 3 | 3 / 3 | 0 | 0,904 | 0,935 | 0,917 (σ 0,010, max 0,923) | 19,7 |

Fitness, précision et nœuds sont des moyennes sur les modèles obtenus. Les trois exécutions de Gemini 2.5 Flash ont été refusées par l'API (HTTP 403 : l'offre gratuite n'est pas ouverte pour le projet Google utilisé). Ce sont des erreurs d'accès, exclues conformément au protocole : Gemini n'a donc pas pu être comparé, et Qwen 3.8 27B a été ajouté pour garder une famille autre que GPT-OSS.

**Conclusion :**

- **Meilleur LLM : GPT-OSS 120B**, avec un F1 moyen de 0,941. Ses trois réponses sont valides du premier coup, sans aucune erreur de format, de syntaxe ni d'activité, et rejouent toutes 100 % des traces (fitness 1,000).
- **Régularité moyenne malgré la température 0.** Les exécutions 1 et 2 renvoient le même arbre, avec une précision de 0,943 et un F1 de 0,971, identiques à ceux de l'Inductive Miner. Cet arbre est structuré autrement (31 nœuds au lieu de 28) : il duplique les trois issues, selon que la consultation est suivie ou non d'examens. L'exécution 3 rend la réévaluation facultative après les examens, ce qui autorise des parcours jamais observés : précision 0,788, F1 0,881. L'écart-type du F1 est de 0,052.
- **GPT-OSS 20B n'aboutit jamais** : 9 erreurs sur 9 tentatives, F1 de 0. À chaque fois, il épuise son budget de 5 000 tokens en raisonnement, sans rendre d'arbre. Le renvoi du message d'erreur ne change rien, puisque le blocage a lieu avant la réponse. À famille et entraînement égaux, la taille fait donc ici la différence entre un modèle utilisable et un modèle inutilisable.
- **Qwen 3.8 27B est 2ᵉ (F1 0,917) et le plus régulier** : trois réponses valides du premier coup, un écart-type de 0,010, environ 85 tokens et 1 s par réponse. Son erreur va dans le sens inverse de celle de GPT-OSS 120B : il est trop strict. Ses arbres rendent obligatoires ensemble Biologie, Imagerie et Avis spécialiste dès qu'un examen est fait. La précision reste donc bonne (jusqu'à 0,984), mais seules 31 % des traces sont rejouées parfaitement (11 % à l'exécution 3, où les examens et la réévaluation deviennent obligatoires). À taille proche de GPT-OSS 20B, il aboutit à chaque fois : c'est la famille, et surtout l'absence de long raisonnement, qui fait la différence.
- **Face à l'Inductive Miner**, le meilleur LLM fait au mieux jeu égal (F1 maximal de 0,971) et reste en dessous en moyenne (0,941 contre 0,971). Aucun LLM ne trouve de modèle plus précis à fitness égale. Sur ce journal propre et très régulier, l'Inductive Miner reste préférable : il est déterministe, instantané, gratuit et ne transmet aucune donnée à un service extérieur. L'intérêt d'un LLM serait plutôt d'ajouter des connaissances métier que le journal ne contient pas.

Clés de lecture pour l'interprétation :

- une **fitness < 1** signifie que le LLM a imposé un ordre trop strict (par exemple Biologie toujours avant Imagerie) ou oublié une possibilité (réévaluation sans examen, départ sans avis) ;
- une **précision faible** signifie qu'il a mis trop d'activités en parallèle ou en option, ce qui autorise beaucoup de parcours jamais observés ;
- un F1 proche de 0,971 signifie que le LLM retrouve à peu près la structure de l'Inductive Miner ; un F1 supérieur est possible si son modèle est plus précis à fitness égale ;
- le nombre d'erreurs et le taux de réussite au premier coup mesurent la fiabilité en usage réel, indépendamment de la qualité du modèle final.

### Limites

- Le LLM reçoit un résumé du journal (variantes et successions directes), pas le journal lui-même : la tâche teste sa capacité à abstraire un comportement en structure de processus. Sur un journal réel avec des centaines de variantes, il faudrait filtrer ou résumer davantage, et la longueur du prompt deviendrait une contrainte.
- Les données sont synthétiques et le processus est très régulier (31 variantes) : l'Inductive Miner est presque optimal ici, donc la marge de progrès laissée aux LLM est faible. L'intérêt des LLM serait plus net sur des journaux bruités ou en combinant le journal avec des connaissances métier (protocoles, consignes de tri).
- La précision par alignements (ETC) dépend de l'état du modèle après chaque préfixe observé ; elle pénalise surtout les parallélismes larges et c'est un choix de mesure parmi d'autres.
- Avec l'offre gratuite de Groq (8 000 tokens par minute, `max_tokens` compris), la réponse des modèles servis par Groq est limitée à 5 000 tokens, et le script attend entre deux appels quand le quota est atteint. Ce plafond suffit largement à GPT-OSS 120B (environ 2 000 à 2 800 tokens par réponse) et à Qwen 3.8 27B (moins de 100). GPT-OSS 20B, lui, le dépasse à chaque fois à cause de son raisonnement, et un budget plus grand n'était pas accessible avec cette offre. Gemini, prévu au départ, n'a pas pu être évalué faute d'accès à l'API ; Qwen 3.8 27B l'a remplacé.
- Les latences de GPT-OSS dans `resultats/resultats_llm.md` incluent les attentes dues au quota de Groq (mesure corrigée depuis) ; elles ne sont pas utilisées dans la comparaison.
- Trois exécutions donnent une première idée de la variabilité mais restent peu pour conclure statistiquement ; le script permet d'en lancer davantage (`--executions 10`).
- Retirer les 198 séjours sans horodatage pourrait biaiser le journal si les dates manquantes n'étaient pas aléatoires ; ici, les dates manquantes touchent toutes les activités dans des proportions proches de leur fréquence, et la répartition des CCMU des séjours retirés est proche de celle des séjours conservés (CCMU 4-5 : 15,6 % contre 11,8 %), donc le biais devrait rester limité.

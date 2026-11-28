from hopal import config as C

SYSTEM_PROMPT = """Tu es un expert en process mining et en modélisation de processus hospitaliers.
Ta tâche : construire un modèle de processus sous forme d'ARBRE DE PROCESSUS (process tree) \
qui décrit le plus fidèlement possible le comportement observé dans un journal d'événements.

Syntaxe de l'arbre (notation pm4py) :
- une activité s'écrit entre apostrophes simples, exactement comme dans la liste fournie : 'Nom activité'
- tau désigne une étape silencieuse (permet de rendre une partie optionnelle)
- ->( A, B, C )  : séquence, A puis B puis C
- X( A, B )      : choix exclusif, soit A soit B
- +( A, B )      : parallélisme, A et B dans un ordre quelconque (entrelacement)
- *( A, B )      : boucle, A est exécuté, puis on peut faire B et refaire A, autant de fois que nécessaire ; \
exactement deux enfants
- une partie optionnelle s'écrit X( A, tau )

Objectifs, par ordre de priorité :
1. Fitness : chaque trace du journal doit pouvoir être rejouée par le modèle.
2. Précision : le modèle ne doit pas autoriser de comportements jamais observés \
(évite les parallélismes et les boucles injustifiés, n'ajoute pas de tau inutiles).
3. Simplicité : le modèle le plus compact possible.

Règles impératives :
- utilise uniquement les activités de la liste, avec l'orthographe exacte (accents, majuscules, espaces) ;
- chaque activité doit apparaître dans l'arbre, et une seule fois si possible ;
- n'invente aucune activité, aucun opérateur et aucune syntaxe en dehors de ->, X, +, *, tau ;
- n'utilise jamais de guillemets doubles autour des activités ;
- réponds avec UN SEUL bloc de code délimité par ```tree et ```, contenant uniquement l'arbre, \
sans aucun commentaire à l'intérieur du bloc."""

FEW_SHOT_USER = """Activités : 'Commande', 'Paiement carte', 'Paiement espèces', 'Emballage', 'Étiquetage', 'Expédition'
Variantes observées (nombre de cas) :
- Commande → Paiement carte → Emballage → Étiquetage → Expédition (40)
- Commande → Paiement espèces → Étiquetage → Emballage → Expédition (25)
- Commande → Paiement carte → Étiquetage → Emballage → Expédition (20)
- Commande → Paiement espèces → Expédition (5)"""

FEW_SHOT_ASSISTANT = """```tree
->( 'Commande', X( 'Paiement carte', 'Paiement espèces' ), X( tau, +( 'Emballage', 'Étiquetage' ) ), 'Expédition' )
```"""


def variants_table(log_df, max_variants=None):
    variants = log_df.groupby(C.CASE)[C.ACT].agg(tuple).value_counts()
    total = int(variants.sum())
    if max_variants:
        variants = variants.head(max_variants)
    return variants, total


def build_user_prompt(log_df, max_variants=None, include_dfg=True):
    acts = log_df[C.ACT].value_counts()
    variants, total = variants_table(log_df, max_variants)
    lines = [
        "Voici un journal d'événements d'un service d'urgences hospitalières "
        f"({total} passages, {log_df[C.ACT].nunique()} activités, "
        f"{log_df.groupby(C.CASE)[C.ACT].agg(tuple).nunique()} variantes).",
        "",
        "Activités (nombre d'occurrences) :",
    ]
    lines += [f"- '{a}' ({n})" for a, n in acts.items()]
    lines += ["", f"Variantes observées ({len(variants)} affichées, nombre de cas entre parenthèses) :"]
    lines += [f"- {' → '.join(v)} ({n})" for v, n in variants.items()]
    if include_dfg:
        d = log_df.sort_values([C.CASE, C.TS])
        nxt = d.groupby(C.CASE)[C.ACT].shift(-1)
        pairs = (d[C.ACT] + " → " + nxt).dropna().value_counts()
        lines += ["", "Relations de succession directe (nombre d'occurrences) :"]
        lines += [f"- {p} ({n})" for p, n in pairs.items()]
    lines += [
        "",
        "Construis l'arbre de processus qui représente ce comportement. "
        "Réponds uniquement avec le bloc ```tree ... ```.",
    ]
    return "\n".join(lines)


def build_messages(log_df, max_variants=None, include_dfg=True, few_shot=True):
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    if few_shot:
        msgs += [
            {"role": "user", "content": FEW_SHOT_USER},
            {"role": "assistant", "content": FEW_SHOT_ASSISTANT},
        ]
    msgs.append({"role": "user", "content": build_user_prompt(log_df, max_variants, include_dfg)})
    return msgs


def feedback_message(errors):
    lines = ["Ta réponse contient les erreurs suivantes :"]
    lines += [f"- {e['type']} : {e['message']}" for e in errors]
    lines += [
        "",
        "Corrige l'arbre en respectant strictement la syntaxe et la liste des activités. "
        "Réponds uniquement avec le bloc ```tree ... ``` corrigé.",
    ]
    return "\n".join(lines)

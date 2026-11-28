import re

from pm4py.objects.process_tree.obj import Operator, ProcessTree

OPERATORS = {"->": Operator.SEQUENCE, "X": Operator.XOR, "+": Operator.PARALLEL, "*": Operator.LOOP}

QUOTE_FIXES = {"‘": "'", "’": "'", "‚": "'", "`": "'", "“": '"', "”": '"', "„": '"', "→": "->", "−": "-"}


class TreeSyntaxError(ValueError):
    pass


def extract_tree_text(response):
    if not response or not response.strip():
        return None
    text = re.sub(r"<think>.*?</think>", "", response, flags=re.S)
    blocks = re.findall(r"```[ \t]*([A-Za-z_-]*)[ \t]*\n(.*?)```", text, flags=re.S)
    tagged = [b for lang, b in blocks if lang.lower() in {"tree", "processtree", "process_tree"}]
    if tagged:
        return tagged[-1].strip()
    if blocks:
        return blocks[-1][1].strip()
    m = re.search(r"(->|X|\+|\*)\s*\(.*\)", text, flags=re.S)
    return m.group(0).strip() if m else None


def _tokenize(text):
    for a, b in QUOTE_FIXES.items():
        text = text.replace(a, b)
    tokens = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif text.startswith("->", i):
            tokens.append(("OP", "->", i))
            i += 2
        elif c in "X+*" and text[i + 1:].lstrip().startswith("("):
            tokens.append(("OP", c, i))
            i += 1
        elif c in "(),":
            tokens.append((c, c, i))
            i += 1
        elif c in "'\"":
            j = text.find(c, i + 1)
            if j < 0:
                raise TreeSyntaxError(f"apostrophe ouvrante sans fermeture à la position {i}")
            label = text[i + 1:j].strip()
            if not label:
                raise TreeSyntaxError(f"activité vide à la position {i}")
            tokens.append(("LABEL", label, i))
            i = j + 1
        elif text.startswith("tau", i) and not (text[i + 3:i + 4].isalnum() or text[i + 3:i + 4] == "_"):
            tokens.append(("TAU", "tau", i))
            i += 3
        else:
            m = re.match(r"[^\s(),]+", text[i:])
            word = m.group(0) if m else c
            raise TreeSyntaxError(
                f"élément non reconnu « {word} » à la position {i} : les activités doivent être "
                "entre apostrophes et les seuls opérateurs autorisés sont ->, X, +, *"
            )
    return tokens


def parse_strict(text):
    if text is None or not text.strip():
        raise TreeSyntaxError("aucun arbre trouvé dans la réponse")
    tokens = _tokenize(text)
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else ("EOF", None, len(text))

    def take(kind):
        nonlocal pos
        tok = peek()
        if tok[0] != kind:
            expected = {"(": "« ( »", ")": "« ) »", ",": "« , »"}.get(kind, kind)
            found = "fin du texte" if tok[0] == "EOF" else f"« {tok[1]} »"
            raise TreeSyntaxError(f"{expected} attendu à la position {tok[2]}, trouvé {found}")
        pos += 1
        return tok

    def node(parent=None):
        nonlocal pos
        tok = peek()
        if tok[0] == "LABEL":
            pos += 1
            return ProcessTree(label=tok[1], parent=parent)
        if tok[0] == "TAU":
            pos += 1
            return ProcessTree(parent=parent)
        if tok[0] == "OP":
            pos += 1
            tree = ProcessTree(operator=OPERATORS[tok[1]], parent=parent)
            take("(")
            tree.children.append(node(tree))
            while peek()[0] == ",":
                pos += 1
                tree.children.append(node(tree))
            take(")")
            if tree.operator == Operator.LOOP and len(tree.children) != 2:
                raise TreeSyntaxError(
                    f"la boucle *( ... ) à la position {tok[2]} a {len(tree.children)} enfant(s) au lieu de 2"
                )
            return tree
        found = "fin du texte" if tok[0] == "EOF" else f"« {tok[1]} »"
        raise TreeSyntaxError(f"activité, tau ou opérateur attendu à la position {tok[2]}, trouvé {found}")

    tree = node()
    if pos != len(tokens):
        raise TreeSyntaxError(f"texte en trop après la fin de l'arbre, à la position {tokens[pos][2]}")
    return tree


def _leaves(tree):
    if not tree.children:
        return [tree.label] if tree.label is not None else []
    return [l for ch in tree.children for l in _leaves(ch)]


def _single_child_ops(tree):
    n = int(bool(tree.children) and len(tree.children) == 1)
    return n + sum(_single_child_ops(c) for c in tree.children)


def validate_response(response, activities):
    errors, warnings = [], []
    text = extract_tree_text(response)
    if text is None:
        errors.append({"type": "format", "message": "aucun bloc ```tree ... ``` ni arbre reconnaissable dans la réponse"})
        return None, text, errors, warnings
    try:
        tree = parse_strict(text)
    except TreeSyntaxError as e:
        errors.append({"type": "syntaxe", "message": str(e)})
        return None, text, errors, warnings
    leaves = _leaves(tree)
    acts = set(activities)
    lower = {a.lower(): a for a in acts}
    for lab in sorted(set(leaves) - acts):
        hint = f" (voulais-tu dire '{lower[lab.lower()]}' ?)" if lab.lower() in lower else ""
        errors.append({"type": "activité inventée", "message": f"'{lab}' n'existe pas dans le journal{hint}"})
    missing = sorted(acts - set(leaves))
    if missing:
        errors.append({
            "type": "activité manquante",
            "message": "absentes de l'arbre : " + ", ".join(f"'{m}'" for m in missing),
        })
    dup = sorted({l for l in leaves if leaves.count(l) > 1})
    if dup:
        warnings.append({"type": "activité dupliquée", "message": ", ".join(f"'{d}'" for d in dup)})
    single = _single_child_ops(tree)
    if single:
        warnings.append({"type": "opérateur à un seul enfant", "message": f"{single} occurrence(s)"})
    return tree, text, errors, warnings

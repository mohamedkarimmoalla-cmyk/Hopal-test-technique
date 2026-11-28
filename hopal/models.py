import time
from pathlib import Path

import pm4py
from pm4py.util import constants as _pm4py_constants
from pm4py.objects.process_tree.obj import Operator, ProcessTree
from pm4py.objects.process_tree.utils.generic import parse as parse_tree_string

from hopal import config as C

_pm4py_constants.SHOW_PROGRESS_BAR = False


def discover_reference(log_df, noise_threshold=0.0):
    return pm4py.discover_process_tree_inductive(
        log_df, noise_threshold=noise_threshold,
        activity_key=C.ACT, case_id_key=C.CASE, timestamp_key=C.TS,
    )


def tree_leaves(tree):
    if not tree.children:
        return [tree.label] if tree.label is not None else []
    out = []
    for ch in tree.children:
        out.extend(tree_leaves(ch))
    return out


def tree_size(tree):
    return 1 + sum(tree_size(ch) for ch in tree.children)


def tree_depth(tree):
    return 1 + max((tree_depth(ch) for ch in tree.children), default=0)


_OP_SYMBOL = {
    Operator.SEQUENCE: "->",
    Operator.XOR: "X",
    Operator.PARALLEL: "+",
    Operator.LOOP: "*",
    Operator.OR: "O",
}


def tree_to_string(tree):
    if not tree.children:
        return "tau" if tree.label is None else "'" + tree.label + "'"
    return _OP_SYMBOL[tree.operator] + "( " + ", ".join(tree_to_string(c) for c in tree.children) + " )"


def tree_to_pretty(tree, indent=0):
    pad = "  " * indent
    if not tree.children:
        return pad + ("tau" if tree.label is None else "'" + tree.label + "'")
    inner = ",\n".join(tree_to_pretty(c, indent + 1) for c in tree.children)
    return pad + _OP_SYMBOL[tree.operator] + "(\n" + inner + "\n" + pad + ")"


def parse_tree(text):
    return parse_tree_string(text)


def _keys():
    return dict(activity_key=C.ACT, case_id_key=C.CASE, timestamp_key=C.TS)


def evaluate_tree(tree, log_df, log_activities=None):
    t0 = time.time()
    net, im, fm = pm4py.convert_to_petri_net(tree)
    fit_align = pm4py.fitness_alignments(log_df, net, im, fm, **_keys())
    prec_align = pm4py.precision_alignments(log_df, net, im, fm, **_keys())
    fit_tbr = pm4py.fitness_token_based_replay(log_df, net, im, fm, **_keys())
    prec_tbr = pm4py.precision_token_based_replay(log_df, net, im, fm, **_keys())
    gen = pm4py.generalization_tbr(log_df, net, im, fm, **_keys())
    simp = pm4py.simplicity_petri_net(net, im, fm)
    f = fit_align["log_fitness"]
    p = prec_align
    leaves = tree_leaves(tree)
    acts = set(log_activities) if log_activities is not None else set(log_df[C.ACT].unique())
    labels = set(leaves)
    return {
        "fitness_alignements": round(float(f), 4),
        "traces_parfaitement_conformes": round(float(fit_align["percentage_of_fitting_traces"]) / 100, 4),
        "precision_alignements": round(float(p), 4),
        "f1": round(float(2 * f * p / (f + p)) if f + p else 0.0, 4),
        "fitness_token_replay": round(float(fit_tbr["log_fitness"]), 4),
        "precision_token_replay": round(float(prec_tbr), 4),
        "generalisation": round(float(gen), 4),
        "simplicite": round(float(simp), 4),
        "noeuds_arbre": tree_size(tree),
        "profondeur_arbre": tree_depth(tree),
        "transitions_visibles": len(leaves),
        "activites_manquantes": sorted(acts - labels),
        "activites_inventees": sorted(labels - acts),
        "activites_dupliquees": sorted({a for a in leaves if leaves.count(a) > 1}),
        "temps_evaluation_s": round(time.time() - t0, 2),
    }


def _render(gviz, path):
    path = Path(path)
    try:
        gviz.format = path.suffix.lstrip(".")
        gviz.render(filename=path.stem, directory=str(path.parent), cleanup=True)
        return path
    except Exception:
        (path.parent / path.stem).unlink(missing_ok=True)
        alt = path.with_suffix(".gv")
        alt.write_text(gviz.source, encoding="utf-8")
        return alt


def save_tree_image(tree, path):
    from pm4py.visualization.process_tree import visualizer as pt_vis
    return _render(pt_vis.apply(tree), path)


def save_bpmn_image(tree, path):
    from pm4py.visualization.bpmn import visualizer as bpmn_vis
    return _render(bpmn_vis.apply(pm4py.convert_to_bpmn(tree)), path)


def tree_to_graphviz_source(tree):
    from pm4py.visualization.process_tree import visualizer as pt_vis
    gviz = pt_vis.apply(tree, parameters={"format": "svg"})
    return gviz.source


def bpmn_to_graphviz_source(tree):
    from pm4py.visualization.bpmn import visualizer as bpmn_vis
    bpmn = pm4py.convert_to_bpmn(tree)
    gviz = bpmn_vis.apply(bpmn, parameters={"format": "svg"})
    return gviz.source

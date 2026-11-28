from dataclasses import replace

import pandas as pd
import streamlit as st

from hopal import config as C
from hopal.cleaning import clean, descriptive_stats, load_clean, load_raw, save_outputs
from hopal.llm_clients import PRESETS, LLMSpec, api_key_for, load_dotenv
from hopal.llm_pipeline import comparison_tables, generate_model, load_results, save_result
from hopal.models import (bpmn_to_graphviz_source, discover_reference, evaluate_tree, tree_to_graphviz_source,
                          tree_to_string)
from hopal.prompting import build_messages
from hopal.validation import parse_strict

st.set_page_config(page_title="HOPAL – LLM et modèles de processus", layout="wide")
load_dotenv()


@st.cache_data(show_spinner="Nettoyage du journal…")
def prepare_clean_log():
    log_df, report = clean(load_raw())
    stats = descriptive_stats(log_df)
    save_outputs(log_df, report, stats)
    return log_df, report, stats


@st.cache_data(show_spinner="Chargement du journal…")
def read_uploaded(content):
    from io import BytesIO
    df = pd.read_csv(BytesIO(content), sep=";", dtype={C.CASE: str, C.ACT: str, C.RES: str})
    df[C.TS] = pd.to_datetime(df[C.TS])
    return df


@st.cache_data(show_spinner="Découverte du modèle de référence (Inductive Miner)…")
def reference(log_df, noise):
    tree = discover_reference(log_df, noise_threshold=noise)
    return tree_to_string(tree), evaluate_tree(tree, log_df)


def render_model(tree_str, key):
    tree = parse_strict(tree_str)
    view = st.radio("Représentation", ["BPMN", "Arbre de processus"], horizontal=True, key=key)
    src = bpmn_to_graphviz_source(tree) if view == "BPMN" else tree_to_graphviz_source(tree)
    st.graphviz_chart(src, width="stretch")
    with st.expander("Notation textuelle"):
        st.code(tree_str, language=None)


def metric_cards(m, ref=None):
    cols = st.columns(4)
    items = [("Fitness (alignements)", "fitness_alignements"), ("Précision (alignements)", "precision_alignements"),
             ("F1", "f1"), ("Simplicité", "simplicite")]
    for col, (label, k) in zip(cols, items):
        delta = None if ref is None else round(m[k] - ref[k], 4)
        col.metric(label, m[k], delta=delta)


st.title("HOPAL – Construction de modèles de processus par LLM")
st.caption("Service d'urgences (données synthétiques) · comparaison des LLM avec un modèle de référence pm4py")

with st.sidebar:
    st.header("1. Journal")
    source = st.radio("Source", ["Journal nettoyé du dépôt", "Importer un CSV nettoyé"])
    if source == "Importer un CSV nettoyé":
        up = st.file_uploader("CSV (séparateur ;) avec colonnes pm4py", type=["csv"])
        if up is None:
            st.info("Importez un fichier ou choisissez le journal du dépôt.")
            st.stop()
        log_df = read_uploaded(up.getvalue())
        report, stats = None, descriptive_stats(log_df)
    else:
        log_df, report, stats = prepare_clean_log()
    st.success(f"{stats['cas']} cas · {stats['activites']} activités · {stats['variantes']} variantes")
    noise = st.slider("Seuil de bruit de l'Inductive Miner", 0.0, 0.5, 0.0, 0.05)

ref_tree, ref_metrics = reference(log_df, noise)

tab1, tab2, tab3 = st.tabs(["Journal et modèle de référence", "Interroger un LLM", "Comparaison des LLM"])

with tab1:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Cas", stats["cas"])
    c2.metric("Événements", stats["evenements"])
    c3.metric("Variantes", stats["variantes"])
    c4.metric("Durée médiane de séjour", f"{stats['duree_sejour_heures']['mediane']} h")
    if report is not None:
        with st.expander("Anomalies détectées et traitements", expanded=False):
            st.dataframe(report, width="stretch", hide_index=True)
    with st.expander("Statistiques descriptives"):
        a, b = st.columns(2)
        a.write("Durée de séjour (heures)")
        a.dataframe(pd.Series(stats["duree_sejour_heures"], name="heures"), width="stretch")
        b.write("Activités (occurrences)")
        b.dataframe(pd.Series(stats["liste_activites"], name="occurrences"), width="stretch")
        st.write("Variantes les plus fréquentes")
        st.dataframe(pd.DataFrame(stats["top_variantes"]), width="stretch", hide_index=True)
    st.subheader(f"Modèle de référence : Inductive Miner (seuil de bruit {noise})")
    metric_cards(ref_metrics)
    render_model(ref_tree, "vue_ref")
    with st.expander("Toutes les métriques"):
        st.json(ref_metrics)

with tab2:
    names = [p.nom for p in PRESETS] + ["Personnalisé (API compatible OpenAI)"]
    choice = st.selectbox("LLM", names)
    if choice.startswith("Personnalisé"):
        base = LLMSpec("Personnalisé", "custom", "", "personnalisée", "inconnue", "API compatible OpenAI")
    else:
        base = next(p for p in PRESETS if p.nom == choice)
    c1, c2 = st.columns(2)
    model = c1.text_input("Identifiant du modèle", value=base.modele)
    url = c2.text_input("URL de base de l'API (vide = valeur par défaut du fournisseur)", value=base.base_url)
    env_key = api_key_for(base)
    key_input = st.text_input(
        f"Clé API ({base.cle_env or 'non requise'})", type="password",
        help="Laisser vide pour utiliser la variable d'environnement ou le fichier .env",
        disabled=base.fournisseur == "ollama",
    )
    if base.cle_env:
        st.caption("Clé trouvée dans l'environnement." if env_key else f"Aucune variable {base.cle_env} trouvée.")
    c1, c2, c3, c4 = st.columns(4)
    temperature = c1.number_input("Température", 0.0, 2.0, 0.0, 0.1)
    attempts = c2.number_input("Tentatives max.", 1, 6, 3)
    few_shot = c3.checkbox("Exemple (few-shot)", value=True)
    dfg = c4.checkbox("Successions directes", value=True)
    max_var = st.slider("Nombre de variantes données au LLM", 1, stats["variantes"], stats["variantes"])
    spec = replace(base, nom=base.nom if base.nom != "Personnalisé" else f"Personnalisé ({model})",
                   modele=model, base_url=url)
    with st.expander("Prompt envoyé"):
        for m in build_messages(log_df, max_variants=max_var, include_dfg=dfg, few_shot=few_shot):
            st.markdown(f"**{m['role']}**")
            st.code(m["content"], language=None)

    if st.button("Interroger le LLM", type="primary"):
        box = st.container()

        def show(entry):
            with box:
                if entry.get("erreurs"):
                    st.warning(f"Tentative {entry['tentative']} : "
                               + " ; ".join(f"{e['type']} — {e['message']}" for e in entry["erreurs"]))
                else:
                    st.success(f"Tentative {entry['tentative']} : modèle valide "
                               f"({entry.get('latence_s')} s)")

        with st.spinner(f"Interrogation de {spec.nom}…"):
            result, _ = generate_model(spec, log_df, api_key=key_input or env_key, max_attempts=int(attempts),
                                       temperature=temperature, max_variants=max_var, include_dfg=dfg,
                                       few_shot=few_shot, callback=show)
        st.session_state["dernier"] = result
        if result["arbre"] is None and result["erreurs_par_type"].get("api"):
            st.error("Appel impossible : " + result["tentatives"][-1]["erreurs"][0]["message"])
        else:
            path = save_result(result)
            st.caption(f"Réponse enregistrée : resultats/llm/{path.name}")

    result = st.session_state.get("dernier")
    if result:
        st.subheader(f"Résultat : {result['llm']} ({result['modele']})")
        st.write(f"Statut : **{result['statut']}** · tentatives : {result['nb_tentatives']} · "
                 f"erreurs : {result['nb_erreurs_total']} {result['erreurs_par_type'] or ''}")
        if result["metriques"]:
            st.caption("Écart affiché par rapport au modèle de référence")
            metric_cards(result["metriques"], ref_metrics)
            render_model(result["arbre"], "vue_llm")
            with st.expander("Toutes les métriques"):
                st.json(result["metriques"])
        for a in result["tentatives"]:
            with st.expander(f"Réponse brute – tentative {a['tentative']}"):
                st.text(a.get("reponse", a.get("erreur_api", "")))

with tab3:
    results = load_results()
    if not results:
        st.info("Aucune réponse enregistrée. Interrogez un LLM dans l'onglet précédent "
                "ou lancez scripts/tache3_benchmark_llm.py.")
    else:
        all_llms = sorted({r["llm"] for r in results})
        keep = st.multiselect("LLM à comparer", all_llms, default=all_llms)
        sel = [r for r in results if r["llm"] in keep]
        detail, summary = comparison_tables(sel, ref_metrics, ref_tree)
        st.subheader("Synthèse par LLM")
        st.dataframe(summary, width="stretch", hide_index=True)
        chart = summary.set_index("LLM")[["fitness_alignements (moy.)", "precision_alignements (moy.)",
                                          "f1 (moy., échec = 0)"]]
        st.bar_chart(chart, stack=False)
        st.subheader("Détail par exécution")
        st.dataframe(detail, width="stretch", hide_index=True)
        st.download_button("Télécharger le tableau (CSV)", detail.to_csv(sep=";", index=False).encode("utf-8"),
                           "comparaison_llm.csv", "text/csv")
        viewable = detail[detail["arbre"].notna()].reset_index(drop=True)
        if not viewable.empty:
            labels = [f"{r['LLM']} – exécution {r['exécution']}" for _, r in viewable.iterrows()]
            i = st.selectbox("Afficher le modèle de", range(len(labels)), format_func=lambda k: labels[k])
            render_model(viewable.loc[i, "arbre"], "vue_comp")

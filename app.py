"""Etymology Graph Explorer — Streamlit front end.

Pick a language, find a word, and the app pulls every recorded etymological
connection out of Neo4j, draws them as a map, and asks a local Llama model to
turn them into a short story about where the word comes from.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import html
import json
import re

import streamlit as st

from etymology import graph, llm, viz
from etymology.config import Settings
from etymology.relations import FAMILIES, describe

st.set_page_config(
    page_title="Etymology Graph Explorer",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

STYLE = """
<style>
  .block-container {padding-top: 2.4rem; padding-bottom: 4rem; max-width: 1180px;}
  h1, h2, h3 {letter-spacing: -0.02em;}
  .hero {font-size: 2.4rem; font-weight: 700; line-height: 1.15; margin-bottom: .4rem;}
  .hero span {
    background: linear-gradient(90deg, #6D4AFF 0%, #0F9B8E 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }
  .tagline {color: #6B6683; font-size: 1.02rem; margin-bottom: 1.6rem;}
  .chip {
    display: inline-block; padding: .18rem .62rem; margin: 0 .32rem .42rem 0;
    border-radius: 999px; font-size: .78rem; border: 1px solid; white-space: nowrap;
  }
  .story {font-size: 1.05rem; line-height: 1.72;}
  .muted {color: #7A7590; font-size: .86rem;}
</style>
"""
st.markdown(STYLE, unsafe_allow_html=True)

EXAMPLES = [
    ("word", "English"),
    ("tala", "Icelandic"),
    ("Zeit", "German"),
    ("verbum", "Latin"),
]
STORY_LENGTHS = {"Short": 120, "Medium": 190, "Long": 280}


# --------------------------------------------------------------------------
# Cached connections and queries
# --------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_settings() -> Settings:
    return Settings.from_env()


@st.cache_resource(show_spinner="Connecting to Neo4j…")
def get_driver():
    settings = get_settings()
    driver = graph.connect(settings)
    graph.ensure_indexes(driver, settings.neo4j_database)
    return driver


@st.cache_resource(show_spinner=False)
def get_llm():
    return llm.client(get_settings())


@st.cache_data(show_spinner=False, ttl=3600)
def load_languages() -> list[tuple[str, int]]:
    return graph.languages(get_driver(), get_settings().neo4j_database)


@st.cache_data(show_spinner=False, ttl=3600)
def load_totals() -> tuple[int, int]:
    return graph.totals(get_driver(), get_settings().neo4j_database)


@st.cache_data(show_spinner=False, ttl=600)
def load_suggestions(language: str, prefix: str) -> list[str]:
    return graph.suggest_words(get_driver(), get_settings().neo4j_database, language, prefix)


@st.cache_data(show_spinner=False, ttl=600)
def load_relations(word: str, language: str, limit: int) -> list[graph.Relation]:
    return graph.relations_for(
        get_driver(), get_settings().neo4j_database, word, language, limit
    )


@st.cache_data(show_spinner=False, ttl=60)
def load_models() -> list[str]:
    return llm.installed_models(get_llm())


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
_MARKDOWN_SPECIALS = re.compile(r"([*_`~\[\]])")


def md(text: str) -> str:
    """Escape markdown so reconstructed forms survive.

    A great many entries are proto-forms written with a leading asterisk
    (*werdʰh₁om). Dropped into markdown they turn into stray emphasis and the
    asterisk wanders off somewhere else in the sentence.
    """
    return _MARKDOWN_SPECIALS.sub(r"\\\1", text)


def jump_to(word: str, language: str) -> None:
    """Move the whole UI to another word — used by the 'explore next' buttons."""
    st.session_state["language_choice"] = language
    st.session_state["prefix"] = word
    st.session_state["word_choice"] = word
    st.session_state["pending"] = (word, language)


def trace(word: str, language: str, limit: int) -> None:
    with st.spinner(f"Walking the graph around “{md(word)}”…"):
        relations = load_relations(word, language, limit)
    st.session_state["trace"] = {"word": word, "language": language, "relations": relations}
    st.session_state["story"] = None


def legend() -> None:
    chips = "".join(
        f'<span class="chip" style="border-color:{family.colour};color:{family.colour};'
        f'background:{family.colour}12">{family.icon} {family.label}</span>'
        for family in FAMILIES[:3]
    )
    st.markdown(f'<div>{chips}</div>', unsafe_allow_html=True)


def connection_error(error: Exception) -> None:
    st.error("Could not reach Neo4j.", icon="🔌")
    st.markdown(
        "The app needs a running Neo4j instance holding the etymology graph. "
        "Start it with:"
    )
    st.code(
        'docker start neo4j-etymology  # or, the first time:\n'
        'docker run -d --name neo4j-etymology \\\n'
        '  -p 7474:7474 -p 7687:7687 \\\n'
        '  -v "$PWD/data/neo4j:/data" \\\n'
        '  -v "$PWD/data/import:/var/lib/neo4j/import" \\\n'
        '  -e NEO4J_AUTH=neo4j/your-password \\\n'
        '  neo4j:latest',
        language="bash",
    )
    st.caption(f"Details: {error}")
    with st.expander("Checklist"):
        st.markdown(
            "- `.env` exists and matches the password you set on the container "
            "(copy `.env.example` to get started)\n"
            "- the container is listening on `bolt://localhost:7687`\n"
            "- the data has been imported — see the README's *Load the data* step"
        )


# --------------------------------------------------------------------------
# Sidebar
# --------------------------------------------------------------------------
def sidebar(words: int, links: int, languages: int) -> dict:
    with st.sidebar:
        st.markdown("### 🌍 Etymology Explorer")
        st.caption("A word graph, read aloud by a local model.")

        st.success(
            f"**Neo4j connected**\n\n{words:,} words · {links:,} connections · "
            f"{languages:,} languages",
            icon="✅",
        )

        models = load_models()
        settings = get_settings()
        if models:
            default = next(
                (m for m in models if m.split(":")[0] == settings.ollama_model.split(":")[0]),
                models[0],
            )
            model = st.selectbox(
                "Local model", models, index=models.index(default),
                help="Served by Ollama on your machine. Nothing is sent to a remote API.",
            )
            narrate = st.toggle("Write an explanation", value=True)
        else:
            st.warning(
                "**Ollama is not reachable**\n\nStart it with `ollama serve`, then "
                f"`ollama pull {settings.ollama_model}`. The graph still works without it.",
                icon="🦙",
            )
            model, narrate = settings.ollama_model, False

        st.divider()
        length = st.select_slider(
            "Length of the story", options=list(STORY_LENGTHS), value="Medium"
        )
        limit = st.slider(
            "Connections to fetch", min_value=10, max_value=150, value=60, step=10,
            help="How many edges to pull from the graph for the chosen word.",
        )
        nodes = st.slider(
            "Words on the map", min_value=5, max_value=40, value=14, step=1,
            help="Keeps the word map readable when a word has many relatives.",
        )

        st.divider()
        with st.expander("About this project"):
            st.markdown(
                "Word relationships come from "
                "[droher/etymology-db](https://github.com/droher/etymology-db), "
                "a structured extraction of Wiktionary's etymology sections.\n\n"
                "The explanations are written by a local model through "
                "[Ollama](https://ollama.com/) — no data leaves your machine."
            )

        return {"model": model, "narrate": narrate, "length": length,
                "limit": limit, "nodes": nodes}


# --------------------------------------------------------------------------
# Result panels
# --------------------------------------------------------------------------
def story_panel(word: str, language: str, relations: list, options: dict) -> None:
    if not options["narrate"]:
        st.info(
            "Explanations are switched off. Turn **Write an explanation** back on "
            "in the sidebar (it needs Ollama running).",
            icon="💤",
        )
        return

    left, right = st.columns([5, 1])
    with right:
        if st.button("Rewrite", width="stretch"):
            st.session_state["story"] = None

    with left:
        if st.session_state.get("story"):
            st.markdown(
                f'<div class="story">{st.session_state["story"]}</div>',
                unsafe_allow_html=True,
            )
        else:
            try:
                text = st.write_stream(
                    llm.stream_explanation(
                        get_llm(), options["model"], word, language, relations,
                        STORY_LENGTHS[options["length"]],
                    )
                )
                st.session_state["story"] = text
            except Exception as error:  # Ollama went away mid-request
                st.warning(f"The local model did not answer: {error}", icon="🦙")

        st.caption(
            "Written by a local model from the connections above. It can only "
            "work with what the database recorded — treat it as a reading of the "
            "data, not a source."
        )


def map_panel(word: str, language: str, relations: list, nodes: int) -> None:
    legend()
    st.graphviz_chart(viz.build_dot(word, language, relations, nodes))
    shown = min(nodes, len(relations))
    st.caption(
        f"Showing {shown} of {len(relations)} connections. Every arrow reads as a "
        "sentence — **A → B** means “A comes from B” — so what “"
        f"{md(word)}” descends from sits on the right, and the words that took it "
        "up sit on the left. Adjust **Words on the map** in the sidebar."
    )


def relatives_panel(word: str, relations: list) -> None:
    grouped: dict[str, list] = {}
    for relation in relations:
        kind = describe(relation.relation)
        grouped.setdefault(kind.family.key, []).append(relation)

    for family in FAMILIES:
        items = grouped.get(family.key)
        if not items:
            continue

        st.markdown(f"#### {family.icon} {family.label}")
        by_kind: dict[tuple[str, bool], list] = {}
        for relation in items:
            by_kind.setdefault((relation.relation, relation.outgoing), []).append(relation)

        for (relation_type, outgoing), group in by_kind.items():
            kind = describe(relation_type)
            safe = md(word)
            heading = (
                f"“{safe}” {kind.label} …" if outgoing else f"… {kind.label} “{safe}”"
            )
            with st.container(border=True):
                st.markdown(f"**{heading}**")
                if kind.description:
                    st.markdown(f'<span class="muted">{kind.description}</span>',
                                unsafe_allow_html=True)
                columns = st.columns(3)
                for index, relation in enumerate(group):
                    with columns[index % 3]:
                        st.button(
                            f"{md(relation.word)} · {relation.language}",
                            key=f"jump-{family.key}-{relation_type}-{outgoing}-{index}",
                            on_click=jump_to,
                            args=(relation.word, relation.language),
                            width="stretch",
                        )
                hidden = group[0].siblings - len(group)
                if hidden > 0:
                    st.caption(
                        f"+ {hidden} more of this kind — raise **Connections to "
                        "fetch** in the sidebar to see them."
                    )
        st.write("")

    st.caption("Click any word to trace its own history.")


def data_panel(word: str, language: str, relations: list) -> None:
    rows = [
        {
            "subject": word if r.outgoing else r.word,
            "relationship": r.relation,
            "object": r.word if r.outgoing else word,
            "language of related word": r.language,
        }
        for r in relations
    ]
    st.dataframe(rows, width="stretch", hide_index=True)
    st.download_button(
        "Download as JSON",
        data=json.dumps(
            {"word": word, "language": language, "connections": rows}, indent=2,
            ensure_ascii=False,
        ),
        file_name=f"{language.lower().replace(' ', '-')}-{word}.json",
        mime="application/json",
    )


# --------------------------------------------------------------------------
# Page
# --------------------------------------------------------------------------
st.markdown(
    '<div class="hero">Where does <span>a word</span> come from?</div>'
    '<div class="tagline">Trace any word through a graph of 2.4 million entries '
    "and watch a local model tell you its story.</div>",
    unsafe_allow_html=True,
)

try:
    get_driver()
    all_languages = load_languages()
    total_words, total_links = load_totals()
except Exception as error:
    connection_error(error)
    st.stop()

if not all_languages:
    st.warning(
        "Neo4j is running but the graph is empty. Follow the **Load the data** "
        "step in the README to import the dataset.",
        icon="📭",
    )
    st.stop()

options = sidebar(total_words, total_links, len(all_languages))
language_names = [name for name, _ in all_languages]
word_counts = dict(all_languages)

# Seed the widgets once. They are keyed so that the "explore next" buttons can
# move them; passing value=/index= as well would fight with that.
st.session_state.setdefault("language_choice", "English")
st.session_state.setdefault("prefix", "wor")

left, middle, right = st.columns([3, 2, 3], vertical_alignment="bottom")
with left:
    language = st.selectbox(
        "Language",
        language_names,
        key="language_choice",
        format_func=lambda name: f"{name} — {word_counts[name]:,} words",
    )
with middle:
    prefix = st.text_input("Starts with", key="prefix")
with right:
    suggestions = load_suggestions(language, prefix)
    if suggestions:
        selected = st.selectbox("Word", suggestions, key="word_choice")
    else:
        selected = None
        st.selectbox("Word", ["no match"], disabled=True)

go = st.button("Trace this word", type="primary", disabled=not suggestions)

if not suggestions:
    st.info(
        f"No {language} word starts with “{md(prefix)}”. Try a shorter beginning, or "
        "another language.",
        icon="🔎",
    )

pending = st.session_state.pop("pending", None)
if pending:
    trace(pending[0], pending[1], options["limit"])
elif go and selected:
    trace(selected, language, options["limit"])

result = st.session_state.get("trace")

if not result:
    st.divider()
    st.markdown("##### Or start with one of these")
    for column, (word, lang) in zip(st.columns(len(EXAMPLES)), EXAMPLES):
        with column:
            st.button(
                f"{word} · {lang}", key=f"example-{word}",
                on_click=jump_to, args=(word, lang), width="stretch",
            )
    st.stop()

word, language_of_word = result["word"], result["language"]
relations = result["relations"]

st.divider()
st.markdown(f"## {md(word)}")
st.markdown(
    f'<span class="muted">{html.escape(language_of_word)}</span>',
    unsafe_allow_html=True,
)

if not relations:
    st.warning(
        f"“{md(word)}” is in the database, but nothing else is recorded as connected "
        "to it. Many rarer entries are like this — try a more common word.",
        icon="🍂",
    )
    st.stop()

metrics = st.columns(3)
metrics[0].metric(
    "Connections", len(relations),
    help="A balanced sample: every kind of link gets a turn, origins first.",
)
metrics[1].metric("Languages touched", len({r.language for r in relations}))
metrics[2].metric("Kinds of link", len({r.relation for r in relations}))

story_tab, map_tab, relatives_tab, data_tab = st.tabs(
    ["📖 The story", "🕸️ Word map", "🔤 Relatives", "🧾 Raw data"]
)
with story_tab:
    story_panel(word, language_of_word, relations, options)
with map_tab:
    map_panel(word, language_of_word, relations, options["nodes"])
with relatives_tab:
    relatives_panel(word, relations)
with data_tab:
    data_panel(word, language_of_word, relations)

<div align="center">

# 🌍 Etymology Graph Explorer

**Trace any word back through 2.4 million entries — and let a local LLM tell you its story.**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.50+-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Neo4j](https://img.shields.io/badge/Neo4j-graph%20database-4581C3?logo=neo4j&logoColor=white)](https://neo4j.com/)
[![Ollama](https://img.shields.io/badge/Ollama-runs%20locally-000000?logo=ollama&logoColor=white)](https://ollama.com/)
[![License](https://img.shields.io/badge/License-MIT-6D4AFF)](LICENSE)

</div>

---

Type a word and the app walks a graph of etymological relationships to find
where it came from, which words in other languages are its relatives, and how it
is put together. A model running on your own machine then reads those raw
connections back to you as a short piece of prose.

No API keys, no cloud calls — the database and the language model both run
locally.

![The Etymology Graph Explorer tracing the English word "word"](docs/screenshots/overview.png)

---

## What you get

| | |
| --- | --- |
| 📖 **The story** | A local Llama model turns the raw graph edges into readable prose — streamed as it writes. |
| 🕸️ **Word map** | The word and its neighbours drawn as a graph, every arrow readable as a sentence: **A → B** means *A comes from B*. |
| 🔤 **Relatives** | Every connection grouped by what it means — where it came from, its relatives, how it is built. Click any word to trace *it* next. |
| 🧾 **Raw data** | The underlying rows, downloadable as JSON. |

### The word map

Everything *word* descends from, on the right; everyone who borrowed it, on the
left. Purple is ancestry, green is kinship.

![The word map for "word", showing its line back to Proto-Indo-European](docs/screenshots/graph.png)

### Relatives

The same connections as cards, grouped by what they mean. Every word is a
button — click one and you are tracing that word instead.

![The Relatives tab, with connections grouped into labelled cards](docs/screenshots/relatives.png)

## How it works

```mermaid
flowchart LR
    U(["You"]) -->|"language + word"| S["Streamlit app"]
    S -->|"Cypher"| N[("Neo4j<br/>2.4M words<br/>3.8M connections")]
    N -->|"relationships"| S
    S -->|"the raw edges, as a prompt"| O["Ollama<br/>llama3.2"]
    O -->|"explanation"| S
    S -->|"story · map · relatives"| U
```

1. Every word in the dataset is a `Word` node carrying its `text` and `language`.
2. Every etymological link is a typed relationship — `borrowed_from`,
   `cognate_of`, `compound_of`, and 24 others.
3. Picking a word pulls its edges out of Neo4j, and those edges — nothing else —
   are what the model is given to write from.

## What is in the graph

| | |
| --- | --- |
| Words | ~2,370,000 |
| Connections | ~3,800,000 |
| Languages | ~3,300 |
| Kinds of connection | 27 |

The 27 relationship types are grouped into three families, which is what the
colours in the app mean:

| Family | Examples | Meaning |
| --- | --- | --- |
| 🌱 **Where it came from** | `inherited_from`, `borrowed_from`, `calque_of` | The word's ancestry |
| 🔗 **Relatives** | `cognate_of`, `doublet_with` | Words that share a history |
| 🧩 **How it is built** | `compound_of`, `has_suffix`, `blend_of` | The word's internal structure |

## Quick start

### Prerequisites

- **Python 3.11+**
- **Docker** — for Neo4j
- **[Ollama](https://ollama.com/)** with a model pulled:
  ```bash
  ollama pull llama3.2
  ```

### 1. Install

```bash
git clone https://github.com/AlexandraBraunschweig/Etymology-Agent.git
cd Etymology-Agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
```

Then set `NEO4J_PASSWORD` in `.env` to whatever you give the container in the
next step. `.env` is git-ignored.

### 3. Get the data

Download `etymology.csv.gz` from
[droher/etymology-db](https://github.com/droher/etymology-db) (~140 MB) and put
it in `data/import/`, then split it into the two files Neo4j's bulk importer
wants:

```bash
python prepare_data.py
```

This writes `data/import/nodes.csv` and `data/import/edges.csv`. It reads the
dump in chunks, so it stays well under a gigabyte of memory.

### 4. Import into Neo4j

Bulk import is far faster than loading the rows one by one, and it runs against
a stopped database:

```bash
docker run --rm \
  -v "$PWD/data/neo4j:/data" \
  -v "$PWD/data/import:/import" \
  neo4j:latest \
  neo4j-admin database import full \
    --nodes=/import/nodes.csv \
    --relationships=/import/edges.csv \
    --overwrite-destination \
    neo4j
```

### 5. Start Neo4j

```bash
docker run -d \
  --name neo4j-etymology \
  -p 7474:7474 -p 7687:7687 \
  -v "$PWD/data/neo4j:/data" \
  -v "$PWD/data/import:/var/lib/neo4j/import" \
  -e NEO4J_AUTH=neo4j/your-password \
  neo4j:latest
```

Afterwards, `docker start neo4j-etymology` is enough to bring it back up.

### 6. Run the app

```bash
streamlit run app.py
```

Open **http://localhost:8501**. The first search is slower than the rest while
Neo4j builds its indexes in the background; after that, lookups are instant.

## Project layout

```
.
├── app.py               # Streamlit UI — layout, tabs, state
├── prepare_data.py      # one-off: raw dump → nodes.csv + edges.csv
├── etymology/
│   ├── config.py        # settings from the environment
│   ├── graph.py         # every Cypher query the app runs
│   ├── llm.py           # the local Ollama model
│   ├── relations.py     # human-readable names for the 27 link types
│   └── viz.py           # Graphviz source for the word map
├── .streamlit/          # theme
├── data/                # dataset + Neo4j store (git-ignored)
└── docs/screenshots/    # images used by this README
```

## A few design decisions

**Direction is preserved.** `abbot borrowed_from abbas` and its reverse mean
opposite things, so the query records which end of each edge the word sits on
and the prompt spells it out. Without that, the model happily inverts a
borrowing.

**Connections are sampled, not truncated.** A common word can have hundreds of
edges, most of them compounds. Taking the first *n* would bury its ancestry
under a pile of derivatives, so the query caps how many edges each relationship
type may contribute and orders the types by family — origins first, spelling
last. That single change took *word* from 4 kinds of connection to 10.

**The model only ever sees the data.** No web lookups, no memory of the word;
the prompt is the edge list and an instruction not to invent anything. If the
graph is thin, the explanation says so.

## Troubleshooting

**"Could not reach Neo4j"** — check the container is up (`docker ps`), and that
`NEO4J_PASSWORD` in `.env` matches the password you set on it.

**"Ollama is not reachable"** — start it with `ollama serve` and confirm the
model is pulled (`ollama list`). The graph, map and relatives all still work
without it; only the written story needs the model.

**Neo4j starts but the graph is empty** — the import step has not run, or the
container is bind-mounting a different folder than the one you imported into.
`docker inspect <container> --format '{{json .Mounts}}'` shows what it is
actually using.

**Searches feel slow** — the app creates its indexes on first connect and Neo4j
fills them in the background. Give it a minute on a fresh import.

**`bad interpreter` after moving the project** — a virtualenv stores absolute
paths, so renaming the folder breaks its scripts. Delete `.venv` and recreate
it.

## Data and licensing

Word relationships come from
[droher/etymology-db](https://github.com/droher/etymology-db), a structured
extraction of Wiktionary's etymology sections. Wiktionary's content is
CC BY-SA — see that repository for the exact terms covering the dataset.

The code in this repository is MIT licensed; see [LICENSE](LICENSE).

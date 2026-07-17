# Etymology Graph Explorer

An interactive tool for tracing the origins and relatives of words. It combines a
[Neo4j](https://neo4j.com/) graph database of etymological relationships with a
local [Ollama](https://ollama.com/) LLM to generate readable explanations of where
a word comes from and how it connects to others across languages.

## How it works

1. You pick a language and type a partial word.
2. The app queries Neo4j for matching words and their linguistic relationships.
3. The raw graph data is passed to a local Llama model, which writes a short,
   readable explanation of the word's history and modern relatives.

The UI is built with [Streamlit](https://streamlit.io/).

## Data source

The etymological dataset comes from
[droher/etymology-db](https://github.com/droher/etymology-db), a structured
database of word origins and relationships derived from Wiktionary.

## Prerequisites

- **Python 3.13** (a virtual environment is used below)
- **Docker** — to run Neo4j
- **Ollama** with the `llama3.2` model pulled:
  ```bash
  ollama pull llama3.2
  ```

## Setup

### 1. Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install streamlit neo4j openai python-dotenv pandas
```

### 2. Start Neo4j

```bash
docker run -d \
  --name neo4j-etymology \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/secretpassword \
  neo4j:latest
```

### 3. Configure environment

Create a `.env` file in the project root (it is git-ignored):

```
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=secretpassword
```

### 4. Load the data

Download the dataset from
[droher/etymology-db](https://github.com/droher/etymology-db) and place it at
`data/import/etymology.csv.gz`, then build the node/edge files for import:

```bash
python prepare_data.py
```

Import the generated `nodes.csv` and `edges.csv` into Neo4j using the
`neo4j-admin` bulk importer.

## Running

With Neo4j and Ollama running, start the app:

```bash
.venv/bin/streamlit run app.py
```

Then open **http://localhost:8501** in your browser. Press `Ctrl+C` in the
terminal to stop it.

## Notes

- `data/`, `.venv/`, and `.env` are git-ignored and are **not** committed to the
  repository — the dataset is large and the Neo4j store contains credential
  material.
- The LLM runs entirely locally via Ollama; no data is sent to an external API.

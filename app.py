import streamlit as st
from neo4j import GraphDatabase
from openai import OpenAI
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize Database and Local AI
neo4j_password = os.getenv("NEO4J_PASSWORD")
if not neo4j_password:
    raise RuntimeError(
        "NEO4J_PASSWORD is not set. Add it to your environment or a .env file "
        "(which is git-ignored) before running the app."
    )

neo4j_driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI", "bolt://localhost:7687"),
    auth=(os.getenv("NEO4J_USER", "neo4j"), neo4j_password)
)
local_client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")

def get_word_suggestions(prefix, language):
    """Fetches up to 50 words that start with the user's input."""
    # We removed the length check so 0 or 1 letter searches work.
    # If prefix is empty, it just returns the first 50 words for that language alphabetically.
    
    query = """
    MATCH (w:Word {language: $language})
    WHERE w.text STARTS WITH $prefix
    RETURN DISTINCT w.text AS word
    ORDER BY word ASC
    LIMIT 50
    """
    with neo4j_driver.session() as session:
        result = session.run(query, prefix=prefix, language=language)
        return [row["word"] for row in result]

def get_word_graph(word, language):
    """Queries Neo4j for linguistic connections."""
    query = """
    MATCH (w:Word {text: $word, language: $language})-[r]-(related:Word)
    RETURN type(r) AS relation, related.text AS related_word, related.language AS related_lang
    LIMIT 30
    """
    with neo4j_driver.session() as session:
        result = session.run(query, word=word, language=language)
        return [{"relation": row["relation"], "word": row["related_word"], "lang": row["related_lang"]} for row in result]

def generate_explanation(word, language, graph_data):
    """Passes the raw graph data to the local Llama model."""
    data_string = "\n".join([f"- {word} is a '{d['relation']}' {d['word']} ({d['lang']})" for d in graph_data])
    prompt = f"I am researching the {language} word '{word}'. Here is the raw relationship data from my database:\n\n{data_string}\n\nBased ONLY on this data, write a fascinating explanation of where this word comes from and its modern relatives."

    response = local_client.chat.completions.create(
        model="llama3.2",
        messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content

# --- STREAMLIT UI ---
st.set_page_config(page_title="Etymology Explorer", page_icon="🌍")
st.title("🌍 Etymology Graph Explorer")

# 1. User picks a language first
user_lang = st.text_input("1. Type a Language:", value="Icelandic")

# 2. User types a partial word to search
search_prefix = st.text_input("2. Search for a word (type at least 2 letters):", value="ta")

# 3. Fetch suggestions from Neo4j based on what they typed
suggestions = get_word_suggestions(search_prefix, user_lang)

# 4. Show the drop-down menu with the database results
if suggestions:
    selected_word = st.selectbox("3. Select the exact word from the database:", suggestions)
else:
    selected_word = None
    st.info("Keep typing to see word suggestions from the database...")

st.divider()

# 5. Execute the search on the selected word
if st.button("Trace Word History") and selected_word:
    with st.spinner(f"Traversing the graph for '{selected_word}'..."):
        graph_data = get_word_graph(selected_word, user_lang)
        
    if not graph_data:
        st.error(f"No further historical connections found for '{selected_word}'.")
    else:
        with st.spinner("Local AI is analyzing the linguistic history..."):
            explanation = generate_explanation(selected_word, user_lang, graph_data)
        
        st.subheader(f"The Story of '{selected_word}'")
        st.markdown(explanation)
        
        with st.expander("View Raw Graph Data"):
            st.json(graph_data)
"""Etymology Graph Explorer — a Neo4j word graph with a local LLM narrator.

The package is deliberately small:

``config``     settings read from the environment
``graph``      every Cypher query the app runs
``llm``        the local Ollama model that writes the explanations
``relations``  human-readable names for the dataset's relationship types
``viz``        Graphviz source for the word map
"""

from .config import Settings

__all__ = ["Settings"]
__version__ = "1.0.0"

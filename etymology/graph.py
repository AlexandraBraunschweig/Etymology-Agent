"""Everything that talks to Neo4j.

The graph holds one node label, ``Word`` (with ``text`` and ``language``
properties), and one relationship per etymological connection, typed with the
dataset's own names such as ``borrowed_from`` or ``cognate_of``.
"""

from __future__ import annotations

from dataclasses import dataclass

from neo4j import Driver, GraphDatabase

from .config import Settings
from .relations import PRIORITY

# A composite index on (language, text) is what makes the prefix search in
# suggest_words fast; without it every keystroke scans all 2.4M word nodes.
INDEXES = (
    "CREATE INDEX word_language_text IF NOT EXISTS FOR (w:Word) ON (w.language, w.text)",
    "CREATE INDEX word_text IF NOT EXISTS FOR (w:Word) ON (w.text)",
)


@dataclass(frozen=True)
class Relation:
    """One edge leading away from the word being explored.

    ``outgoing`` records the direction as stored in the graph, which matters:
    "*abbot* borrowed_from *abbas*" and the reverse say very different things.
    ``siblings`` is how many edges of this same type and direction exist in
    total, so the UI can admit when it is only showing a sample.
    """

    relation: str
    outgoing: bool
    word: str
    language: str
    siblings: int = 1

    def as_sentence(self, source_word: str, source_language: str) -> str:
        """Render the edge as an unambiguous one-liner, subject first."""
        left = f'"{source_word}" ({source_language})'
        right = f'"{self.word}" ({self.language})'
        if not self.outgoing:
            left, right = right, left
        return f"{left} --{self.relation}--> {right}"


def connect(settings: Settings) -> Driver:
    """Open a driver and fail fast if the database is not reachable."""
    driver = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )
    driver.verify_connectivity()
    return driver


def ensure_indexes(driver: Driver, database: str) -> bool:
    """Create the lookup indexes if they are missing.

    Index creation returns immediately and populates in the background, so this
    is cheap to call on every start. Returns False when the connected user is
    not allowed to write schema, which is not fatal — searches are just slower.
    """
    try:
        for statement in INDEXES:
            driver.execute_query(statement, database_=database)
        return True
    except Exception:
        return False


def totals(driver: Driver, database: str) -> tuple[int, int]:
    """Total number of words and connections in the graph."""
    words = driver.execute_query(
        "MATCH (w:Word) RETURN count(w) AS n", database_=database
    ).records[0]["n"]
    links = driver.execute_query(
        "MATCH ()-[r]->() RETURN count(r) AS n", database_=database
    ).records[0]["n"]
    return words, links


def languages(driver: Driver, database: str) -> list[tuple[str, int]]:
    """Every language in the graph, most words first."""
    result = driver.execute_query(
        """
        MATCH (w:Word)
        WHERE w.language IS NOT NULL
        RETURN w.language AS language, count(*) AS words
        ORDER BY words DESC, language ASC
        """,
        database_=database,
    )
    return [(row["language"], row["words"]) for row in result.records]


def suggest_words(
    driver: Driver, database: str, language: str, prefix: str, limit: int = 50
) -> list[str]:
    """Words in ``language`` starting with ``prefix``, alphabetically."""
    result = driver.execute_query(
        """
        MATCH (w:Word {language: $language})
        WHERE w.text STARTS WITH $prefix
        RETURN DISTINCT w.text AS word
        ORDER BY word ASC
        LIMIT $limit
        """,
        language=language,
        prefix=prefix,
        limit=limit,
        database_=database,
    )
    return [row["word"] for row in result.records]


def relations_for(
    driver: Driver,
    database: str,
    word: str,
    language: str,
    limit: int = 60,
    per_type: int | None = None,
) -> list[Relation]:
    """Connections touching ``word``, in either direction.

    A busy word such as *water* has hundreds of edges, most of them compounds.
    Taking the first N would drown out its ancestry, so the query instead caps
    how many edges each relationship type may contribute and orders the types
    by ``relations.PRIORITY`` — origins first, word-building last.
    """
    per_type = per_type or max(4, limit // 8)
    result = driver.execute_query(
        """
        MATCH (w:Word {text: $word, language: $language})-[r]-(related:Word)
        WHERE NOT (related.text = $word AND related.language = $language)
        WITH DISTINCT
            type(r) AS relation,
            startNode(r) = w AS outgoing,
            related.text AS text,
            related.language AS lang
        ORDER BY relation ASC, lang ASC, text ASC
        WITH relation, outgoing, collect({text: text, lang: lang}) AS items
        WITH relation, outgoing, items, size(items) AS total,
             coalesce($priority[relation], 99) AS rank
        ORDER BY rank ASC, total DESC, relation ASC
        UNWIND items[0..$per_type] AS item
        RETURN relation, outgoing, item.text AS word, item.lang AS language, total
        LIMIT $limit
        """,
        word=word,
        language=language,
        priority=PRIORITY,
        per_type=per_type,
        limit=limit,
        database_=database,
    )
    return [
        Relation(
            relation=row["relation"],
            outgoing=row["outgoing"],
            word=row["word"],
            language=row["language"],
            siblings=row["total"],
        )
        for row in result.records
    ]

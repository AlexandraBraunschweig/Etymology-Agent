"""Turn the raw etymology dump into CSVs the Neo4j bulk importer understands.

The source file from droher/etymology-db is one row per relationship. Neo4j's
importer wants two files instead: unique nodes, and the edges between them.

The dump is read in chunks so this runs in a few hundred megabytes of memory
rather than loading a gigabyte-scale table all at once.

    python prepare_data.py
    python prepare_data.py --source path/to/etymology.csv.gz
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

DEFAULT_SOURCE = Path("data/import/etymology.csv.gz")
DEFAULT_NODES = Path("data/import/nodes.csv")
DEFAULT_EDGES = Path("data/import/edges.csv")
DEFAULT_CHUNK_ROWS = 500_000

# The dump has more columns than we need (position, group_tag, ...).
COLUMNS = [
    "term_id", "lang", "term",
    "reltype",
    "related_term_id", "related_lang", "related_term",
]

NODE_HEADER = ":ID,language,text,:LABEL\n"
EDGE_HEADER = ":START_ID,:END_ID,:TYPE\n"

IMPORT_COMMAND = """\
docker run --rm \\
  -v "$PWD/data/neo4j:/data" \\
  -v "$PWD/data/import:/import" \\
  neo4j:latest \\
  neo4j-admin database import full \\
    --nodes=/import/nodes.csv \\
    --relationships=/import/edges.csv \\
    --overwrite-destination \\
    neo4j"""


def _nodes_from(chunk: pd.DataFrame, seen: set[str]) -> pd.DataFrame:
    """Unique word nodes in this chunk that we have not written yet."""
    left = chunk[["term_id", "lang", "term"]]
    right = chunk[["related_term_id", "related_lang", "related_term"]]
    left.columns = right.columns = [":ID", "language", "text"]

    nodes = pd.concat([left, right], ignore_index=True)
    nodes = nodes.dropna(subset=[":ID"]).drop_duplicates(subset=[":ID"])
    nodes = nodes[~nodes[":ID"].isin(seen)].copy()
    nodes[":LABEL"] = "Word"
    return nodes


def _edges_from(chunk: pd.DataFrame) -> pd.DataFrame:
    """Relationships in this chunk that have both endpoints."""
    edges = chunk[["term_id", "related_term_id", "reltype"]].copy()
    edges.columns = [":START_ID", ":END_ID", ":TYPE"]
    return edges.dropna().drop_duplicates()


def prepare(
    source: Path, nodes_path: Path, edges_path: Path, chunk_rows: int
) -> tuple[int, int]:
    """Write the node and edge files; return how many rows each ended up with."""
    nodes_path.parent.mkdir(parents=True, exist_ok=True)
    edges_path.parent.mkdir(parents=True, exist_ok=True)

    seen: set[str] = set()
    node_total = edge_total = 0

    with (
        nodes_path.open("w", newline="", encoding="utf-8") as nodes_out,
        edges_path.open("w", newline="", encoding="utf-8") as edges_out,
    ):
        nodes_out.write(NODE_HEADER)
        edges_out.write(EDGE_HEADER)

        reader = pd.read_csv(
            source,
            compression="gzip",
            usecols=COLUMNS,
            dtype=str,
            chunksize=chunk_rows,
        )
        with reader:
            for number, chunk in enumerate(reader, start=1):
                nodes = _nodes_from(chunk, seen)
                seen.update(nodes[":ID"])
                nodes.to_csv(nodes_out, header=False, index=False)
                node_total += len(nodes)

                edges = _edges_from(chunk)
                edges.to_csv(edges_out, header=False, index=False)
                edge_total += len(edges)

                print(
                    f"  chunk {number:>3}  ·  {node_total:>10,} words  ·  "
                    f"{edge_total:>10,} connections",
                    flush=True,
                )

    return node_total, edge_total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE,
                        help=f"compressed dump to read (default: {DEFAULT_SOURCE})")
    parser.add_argument("--nodes", type=Path, default=DEFAULT_NODES,
                        help=f"node file to write (default: {DEFAULT_NODES})")
    parser.add_argument("--edges", type=Path, default=DEFAULT_EDGES,
                        help=f"edge file to write (default: {DEFAULT_EDGES})")
    parser.add_argument("--chunk-rows", type=int, default=DEFAULT_CHUNK_ROWS,
                        help=f"rows per chunk (default: {DEFAULT_CHUNK_ROWS:,})")
    args = parser.parse_args()

    if not args.source.exists():
        print(f"Source file not found: {args.source}\n", file=sys.stderr)
        print(
            "Download etymology.csv.gz from "
            "https://github.com/droher/etymology-db and put it there, or pass "
            "--source with its location.",
            file=sys.stderr,
        )
        return 1

    print(f"Reading {args.source} in chunks of {args.chunk_rows:,} rows…")
    words, connections = prepare(args.source, args.nodes, args.edges, args.chunk_rows)

    print(f"\nWrote {words:,} words to {args.nodes}")
    print(f"Wrote {connections:,} connections to {args.edges}")
    print("\nNow import them into Neo4j (the container must be stopped first):\n")
    print(IMPORT_COMMAND)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

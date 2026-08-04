"""Builds the Graphviz DOT source for the word map.

Streamlit renders DOT directly via ``st.graphviz_chart``, so no extra drawing
dependency is needed. The layout runs left to right, which puts the sources a
word came from on the left and the words built from it on the right.
"""

from __future__ import annotations

from .graph import Relation
from .relations import describe

CENTRE_FILL = "#2E2A47"
CENTRE_TEXT = "#FFFFFF"
NODE_TEXT = "#22203A"
MUTED_TEXT = "#7A7590"


def _escape(text: str) -> str:
    """Escape a string for use inside a Graphviz HTML-like label."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _label(word: str, language: str, *, centre: bool = False) -> str:
    """An HTML-like label: the word in bold above its language in small grey."""
    colour = CENTRE_TEXT if centre else NODE_TEXT
    sub_colour = "#CFC9E8" if centre else MUTED_TEXT
    size = 13 if centre else 11
    return (
        f'<<FONT POINT-SIZE="{size}" COLOR="{colour}"><B>{_escape(word)}</B></FONT>'
        f'<BR/><FONT POINT-SIZE="8" COLOR="{sub_colour}">{_escape(language)}</FONT>>'
    )


def _tint(colour: str) -> str:
    """A very light version of a family colour, for node fills."""
    tints = {
        "#6D4AFF": "#F1EDFE",
        "#0F9B8E": "#E7F6F4",
        "#D9761A": "#FCF0E4",
        "#7A7590": "#F2F1F6",
    }
    return tints.get(colour, "#F2F1F6")


def build_dot(word: str, language: str, relations: list[Relation], limit: int = 24) -> str:
    """Return DOT source for ``word`` surrounded by its closest connections."""
    lines = [
        "digraph etymology {",
        # size caps the drawing so a word with many relatives scales down to fit
        # instead of turning the page into an endless column.
        '  graph [rankdir=LR, bgcolor="transparent", pad=0.3, nodesep=0.16,'
        ' ranksep=1.3, splines=spline, size="10.5,6.5"];',
        '  node  [shape=box, style="filled,rounded", penwidth=1.1,'
        ' fontname="Helvetica", margin="0.17,0.10"];',
        '  edge  [fontname="Helvetica", fontsize=8.5, color="#C9C4DC",'
        ' fontcolor="#8A85A0", penwidth=1.1, arrowsize=0.6];',
        f'  n0 [label={_label(word, language, centre=True)},'
        f' fillcolor="{CENTRE_FILL}", color="{CENTRE_FILL}"];',
    ]

    for index, relation in enumerate(relations[:limit], start=1):
        kind = describe(relation.relation)
        node = f"n{index}"
        lines.append(
            f"  {node} [label={_label(relation.word, relation.language)},"
            f' fillcolor="{_tint(kind.family.colour)}", color="{kind.family.colour}"];'
        )
        head, tail = ("n0", node) if relation.outgoing else (node, "n0")
        lines.append(
            f'  {head} -> {tail} [label="{kind.label}",'
            f' color="{kind.family.colour}55"];'
        )

    lines.append("}")
    return "\n".join(lines)

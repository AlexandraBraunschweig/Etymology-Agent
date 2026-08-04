"""Human-readable names for the relationship types used by the dataset.

The graph stores relationships with terse machine names such as
``learned_borrowing_from``. Everything the UI needs to present them nicely --
a label, a one-line explanation and a colour -- lives here.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Family:
    """A group of related relationship types, used for colouring and grouping."""

    key: str
    label: str
    icon: str
    colour: str


ANCESTRY = Family("ancestry", "Where it came from", "🌱", "#6D4AFF")
KIN = Family("kin", "Relatives", "🔗", "#0F9B8E")
FORMATION = Family("formation", "How it is built", "🧩", "#D9761A")
OTHER = Family("other", "Other connections", "•", "#7A7590")

FAMILIES = (ANCESTRY, KIN, FORMATION, OTHER)


@dataclass(frozen=True)
class RelationKind:
    """How to describe one relationship type to a reader."""

    label: str
    description: str
    family: Family


RELATION_KINDS: dict[str, RelationKind] = {
    # --- ancestry: where the word came from -------------------------------
    "inherited_from": RelationKind(
        "inherited from",
        "Passed down through an unbroken line of native speech.",
        ANCESTRY,
    ),
    "derived_from": RelationKind(
        "derived from",
        "Formed from an earlier word, directly or through intermediaries.",
        ANCESTRY,
    ),
    "borrowed_from": RelationKind(
        "borrowed from",
        "Taken over from another language.",
        ANCESTRY,
    ),
    "learned_borrowing_from": RelationKind(
        "learned borrowing from",
        "Borrowed deliberately from a classical or scholarly source.",
        ANCESTRY,
    ),
    "semi_learned_borrowing_from": RelationKind(
        "semi-learned borrowing from",
        "Borrowed from a learned source, then reshaped by ordinary sound change.",
        ANCESTRY,
    ),
    "unadapted_borrowing_from": RelationKind(
        "unadapted borrowing from",
        "Borrowed and kept in its original spelling and shape.",
        ANCESTRY,
    ),
    "orthographic_borrowing_from": RelationKind(
        "orthographic borrowing from",
        "Borrowed in spelling only; the pronunciation stayed local.",
        ANCESTRY,
    ),
    "calque_of": RelationKind(
        "calque of",
        "A piece-by-piece translation of a foreign expression.",
        ANCESTRY,
    ),
    "semantic_loan_of": RelationKind(
        "semantic loan of",
        "An existing word that picked up a new sense from another language.",
        ANCESTRY,
    ),
    "phono-semantic_matching_of": RelationKind(
        "phono-semantic matching of",
        "A borrowing chosen to echo both the sound and the meaning of its source.",
        ANCESTRY,
    ),
    "named_after": RelationKind(
        "named after",
        "Coined from the name of a person or a place.",
        ANCESTRY,
    ),
    # --- kin: words that share a history ----------------------------------
    "cognate_of": RelationKind(
        "cognate of",
        "Shares a common ancestor — a relative, not a borrowing.",
        KIN,
    ),
    "doublet_with": RelationKind(
        "doublet with",
        "Same ultimate origin, but it arrived by a different route.",
        KIN,
    ),
    "etymologically_related_to": RelationKind(
        "etymologically related to",
        "Connected somewhere in its history.",
        KIN,
    ),
    # --- formation: how the word is put together --------------------------
    "compound_of": RelationKind(
        "compound of",
        "Made by joining whole words together.",
        FORMATION,
    ),
    "blend_of": RelationKind(
        "blend of",
        "Two words merged into one, as smoke and fog gave smog.",
        FORMATION,
    ),
    "has_affix": RelationKind(
        "built with affix",
        "Built with one or more affixes.",
        FORMATION,
    ),
    "has_prefix": RelationKind(
        "built with prefix",
        "Built with a prefix.",
        FORMATION,
    ),
    "has_suffix": RelationKind(
        "built with suffix",
        "Built with a suffix.",
        FORMATION,
    ),
    "has_confix": RelationKind(
        "built with confix",
        "Built with a prefix and a suffix acting together.",
        FORMATION,
    ),
    "has_root": RelationKind(
        "built on root",
        "Built on this root.",
        FORMATION,
    ),
    "has_prefix_with_root": RelationKind(
        "built from prefix and root",
        "Built from a prefix attached to a root.",
        FORMATION,
    ),
    "clipping_of": RelationKind(
        "clipping of",
        "A shortened form of a longer word.",
        FORMATION,
    ),
    "abbreviation_of": RelationKind(
        "abbreviation of",
        "A shortened written form.",
        FORMATION,
    ),
    "initialism_of": RelationKind(
        "initialism of",
        "Formed from the initial letters of a phrase.",
        FORMATION,
    ),
    "back-formation_from": RelationKind(
        "back-formation from",
        "Created by trimming off what looked like an affix.",
        FORMATION,
    ),
    "is_onomatopoeic": RelationKind(
        "onomatopoeic",
        "Imitates the sound it names.",
        FORMATION,
    ),
}


_FAMILY_RANK = {family.key: rank for rank, family in enumerate(FAMILIES)}

#: Sort order handed to Neo4j so that, when a word has more connections than we
#: can show, the ones explaining its origin win over the ones about spelling.
PRIORITY: dict[str, int] = {
    name: _FAMILY_RANK[kind.family.key] for name, kind in RELATION_KINDS.items()
}


def describe(relation: str) -> RelationKind:
    """Look up a relationship type, falling back to a readable default."""
    known = RELATION_KINDS.get(relation)
    if known is not None:
        return known
    return RelationKind(relation.replace("_", " "), "", OTHER)

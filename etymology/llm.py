"""The local LLM that turns raw graph edges into readable prose.

Ollama exposes an OpenAI-compatible API, so the official ``openai`` client can
talk to it unchanged. Nothing leaves the machine.
"""

from __future__ import annotations

from collections.abc import Iterator

from openai import OpenAI

from .config import Settings
from .graph import Relation

SYSTEM_PROMPT = (
    "You are a historical linguist writing for a curious general reader. "
    "You are given raw edges from an etymology database and nothing else. "
    "Never invent a connection that is not in the data, and never guess at a "
    "meaning you were not given."
)

USER_PROMPT = """\
Here are the recorded connections for the {language} word "{word}".
Each line reads subject, relationship, object.

{facts}

Write about {words} words of flowing prose for someone who loves language but
is not a linguist. Cover, in this order and only where the data supports it:

1. where the word comes from,
2. the most striking relatives in other languages,
3. how the word is put together.

Rules: use only the connections above; name the languages involved; if the
data is thin, say so plainly instead of speculating. No headings, no bullet
points, no preamble such as "Certainly" — start with the word itself.
"""


def client(settings: Settings) -> OpenAI:
    """An OpenAI-compatible client pointed at the local Ollama server."""
    # Ollama ignores the key, but the client insists on one being present.
    return OpenAI(base_url=settings.ollama_base_url, api_key="ollama", timeout=120.0)


def installed_models(llm: OpenAI, timeout: float = 3.0) -> list[str]:
    """Model names Ollama has pulled, or an empty list if it is unreachable."""
    try:
        listing = llm.with_options(timeout=timeout).models.list()
    except Exception:
        return []
    return [model.id for model in listing.data]


def has_model(llm: OpenAI, model: str) -> bool:
    """Whether ``model`` is available, tolerating Ollama's ``:latest`` suffix."""
    names = installed_models(llm)
    return any(name == model or name.split(":")[0] == model.split(":")[0] for name in names)


def build_prompt(
    word: str, language: str, relations: list[Relation], words: int = 180
) -> str:
    """Turn the graph edges into the user message sent to the model."""
    facts = "\n".join(relation.as_sentence(word, language) for relation in relations)
    return USER_PROMPT.format(word=word, language=language, facts=facts, words=words)


def stream_explanation(
    llm: OpenAI,
    model: str,
    word: str,
    language: str,
    relations: list[Relation],
    words: int = 180,
) -> Iterator[str]:
    """Yield the explanation token by token so the UI can render as it arrives."""
    stream = llm.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(word, language, relations, words)},
        ],
        temperature=0.4,
        stream=True,
    )
    for chunk in stream:
        if not chunk.choices:
            continue
        piece = chunk.choices[0].delta.content
        if piece:
            yield piece

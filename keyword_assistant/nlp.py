"""NLP helpers: tokenisation, stop-words, stemming and keyword extraction.

Only NLTK's rule-based Porter stemmer is used, so no corpus downloads are
required for the project to run out of the box.
"""

import re
from typing import List

from nltk.stem import PorterStemmer
from sklearn.feature_extraction.text import CountVectorizer

_stemmer = PorterStemmer()

# Compact English stop-word list (avoids needing nltk.download('stopwords')).
STOPWORDS = frozenset(
    """a about above after again against all am an and any are as at be because
    been before being below between both but by can did do does doing down during
    each few for from further had has have having he her here hers him his how i
    if in into is it its just me more most my no nor not now of off on once only
    or other our out over own same she should so some such than that the their
    them then there these they this those through to too under until up very was
    we were what when where which while who whom why will with you your""".split()
)

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def tokenize(text: str) -> List[str]:
    """Lower-case word tokenizer."""
    return _TOKEN_RE.findall(text.lower())


def stem(word: str) -> str:
    return _stemmer.stem(word)


def stem_text(text: str) -> str:
    """Tokenize and stem a string, returning the stems joined by spaces."""
    return " ".join(stem(t) for t in tokenize(text))


def content_tokens(text: str) -> List[str]:
    """Tokens with stop-words removed."""
    return [t for t in tokenize(text) if t not in STOPWORDS]


def extract_keywords(text: str, top_n: int = 15, ngram_range=(1, 3)) -> List[str]:
    """Extract candidate keywords/phrases from free text (a topic description,
    a competitor page, etc.).

    Phrases are scored by frequency, then by length so that a phrase such as
    "machine learning" beats its single words when both occur equally often.
    Phrases that begin/end with a stop-word are dropped.
    """
    if not text or not text.strip():
        return []
    vec = CountVectorizer(
        ngram_range=ngram_range,
        token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9]+\b",
        lowercase=True,
    )
    try:
        counts = vec.fit_transform([text])
    except ValueError:  # empty vocabulary
        return []
    terms = vec.get_feature_names_out()
    freqs = counts.toarray()[0]

    scored = []
    for term, freq in zip(terms, freqs):
        words = term.split()
        if words[0] in STOPWORDS or words[-1] in STOPWORDS:
            continue
        if any(len(w) < 2 for w in words):
            continue
        scored.append((freq, len(words), term))
    scored.sort(key=lambda x: (-x[0], -x[1], x[2]))

    # Drop a shorter term if a longer chosen phrase contains it with equal freq.
    chosen: List[tuple] = []
    for freq, n, term in scored:
        if any(term in longer and freq <= f for f, _, longer in chosen if longer != term):
            continue
        chosen.append((freq, n, term))
        if len(chosen) >= top_n:
            break
    return [t for _, _, t in chosen]

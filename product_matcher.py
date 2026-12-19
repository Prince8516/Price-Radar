
import re
from difflib import SequenceMatcher
from typing import Tuple


def _normalize(text: str) -> str:
    """Normalize product names for comparison."""
    text = str(text).lower().strip()

    # Remove punctuation and special characters
    text = re.sub(r"[^a-z0-9\s]", " ", text)

    # Normalize whitespace
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def is_exact_product_match(
    query: str,
    product_title: str,
    min_score: int = 70
) -> Tuple[bool, float]:
    """
    Compare searched product with scraped product title.

    Returns:
        (is_match, match_score)
    """

    if not query or not product_title:
        return False, 0.0

    q = _normalize(query)
    p = _normalize(product_title)

    if not q or not p:
        return False, 0.0

    # Exact match
    if q == p:
        return True, 100.0

    # Query contained in product title
    if q in p:
        return True, 95.0

    query_words = set(q.split())
    product_words = set(p.split())

    # Word similarity
    common = query_words.intersection(product_words)

    if not query_words:
        return False, 0.0

    word_score = (len(common) / len(query_words)) * 100

    # Sequence similarity
    sequence_score = SequenceMatcher(None, q, p).ratio() * 100

    score = max(word_score, sequence_score)

    return score >= min_score, round(score, 2)

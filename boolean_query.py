"""
boolean_query.py  -   parsing and evaluating Boolean queries

  A AND B      -> documents matching A  intersect  documents matching B
  A AND NOT B  -> documents matching A  minus      documents matching B
  A OR B       -> documents matching A  union      documents matching B
(A and B may each be a single word or a phrase; operators are evaluated left to right.)
"""
import re

from document_loader import natural_key
from phrase_query import phrase_match


def parse_query(q):
    """'a b AND c d AND NOT e'  ->  [(None,'a b'), ('AND','c d'), ('AND NOT','e')]"""
    q = q.strip().replace("\u201c", "").replace("\u201d", "").replace('"', "")
    parts = re.split(r"\s+(AND\s+NOT|AND|OR)\s+", q, flags=re.IGNORECASE)
    ops = [(None, parts[0].strip())]
    for i in range(1, len(parts), 2):
        op = re.sub(r"\s+", " ", parts[i].upper())
        ops.append((op, parts[i + 1].strip()))
    return ops


def evaluate_boolean(index, ops, strip_punct=False):
    """
    Returns (matched_docs_sorted, positions, positive_phrases)
      positions        : doc -> start positions of the first phrase (for display)
      positive_phrases : phrases that count toward the query vector (an AND NOT phrase does not)
    """
    matched = None
    positions = {}
    positive_phrases = []
    for op, phrase in ops:
        m = phrase_match(index, phrase, strip_punct)
        docs_m = set(m)
        if op is None:
            matched = docs_m
            positions = m
            positive_phrases.append(phrase)
        elif op == "AND":
            matched &= docs_m
            positive_phrases.append(phrase)
        elif op == "OR":
            matched |= docs_m
            for d, s in m.items():
                positions.setdefault(d, s)
            positive_phrases.append(phrase)
        elif op == "AND NOT":
            matched -= docs_m  # excluded phrase is NOT part of the query vector
    return sorted(matched, key=natural_key), positions, positive_phrases

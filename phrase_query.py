"""
A phrase matches when word k sits at (start + k - 1) in the Same document
"""
from tokenizer import tokenize


def phrase_match(index, phrase, strip_punct=False):
    words = tokenize(phrase, strip_punct)
    if not words or any(w not in index for w in words):
        return {}
    result = {}
    first = index[words[0]]
    for d, starts in first.items():
        ok = []
        for s in starts:
            if all(
                (s + i) in index[w].get(d, ())
                for i, w in enumerate(words[1:], start=1)
            ):
                ok.append(s)
        if ok:
            result[d] = ok
    return result

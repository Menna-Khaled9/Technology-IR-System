"""
 query vector, similarity scores and ranking

  query weight(Normalization) = (1 + log10 tf_q) x collection IDF, then divided by the query vector length
  similarity   = sum( normalized query weight x normalized document weight )   (cosine)
  ranking      = matching documents sorted by similarity, highest first
"""
import math

from document_loader import natural_key
from tokenizer import tokenize


def build_query_vector(positive_phrases, idf, strip_punct=False):
    """-> (rows, q_length); rows = [{term, wtf, tfidf, norm}]"""
    q_tokens = []
    for p in positive_phrases:
        q_tokens += tokenize(p, strip_punct)
    counts = {}
    for t in q_tokens:
        counts[t] = counts.get(t, 0) + 1
    rows = []
    for t, c in counts.items():
        w = 1 + math.log10(c)
        rows.append({"term": t, "wtf": w, "tfidf": w * idf.get(t, 0.0)})  # unseen term -> contributes 0

        ############ Vector  Length
    q_len = math.sqrt(sum(r["tfidf"] ** 2 for r in rows))
    for r in rows:

        ############## normalization

        r["norm"] = r["tfidf"] / q_len if q_len > 0 else 0.0
    return rows, q_len

############# similaity

def compute_similarity(rows, norm, matched_docs):
    """-> {doc: cosine similarity}"""
    return {
        d: sum(r["norm"] * norm.get(r["term"], {}).get(d, 0.0) for r in rows)
        for d in matched_docs
    }


def rank_documents(matched_docs, sim):
    """highest similarity first; ties -> natural document order"""
    return sorted(matched_docs, key=lambda d: (-round(sim[d], 12), natural_key(d)))

"""
tfidf.py  -  STEP 3c: TF-IDF matrix, document vector lengths, normalized TF-IDF

  TF-IDF           = weighted TF * IDF
  vector length    = sqrt( sum of squared TF-IDF of the document )
  normalized TFIDF = TF-IDF / vector length
"""
import math

from TF import compute_tf, compute_weighted_tf



def compute_tfidf(wtf, idf):
   
    return {t: {d: w * idf[t] for d, w in per_doc.items()} for t, per_doc in wtf.items()}


def compute_vector_lengths(tfidf, terms, doc_ids):
    """-> {doc: length}"""
    return {d: math.sqrt(sum(tfidf[t][d] ** 2 for t in terms)) for d in doc_ids}


def compute_normalized(tfidf, lengths, terms, doc_ids):
    return {
        t: {d: (tfidf[t][d] / lengths[d]) if lengths[d] > 0 else 0.0 for d in doc_ids}
        for t in terms
    }

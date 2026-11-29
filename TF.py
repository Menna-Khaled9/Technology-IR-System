"""
  raw TF       = number of positions of the term in the document
  weighted TF  = 1 + log10(TF)   , weighted tf=0   if   tf=0 
"""
import math


def compute_tf(index, terms, doc_ids):
    return {t: {d: len(index[t].get(d, [])) for d in doc_ids} for t in terms}


def weighted_tf(raw):
    return 1 + math.log10(raw) if raw > 0 else 0.0


def compute_weighted_tf(tf):
    return {t: {d: weighted_tf(raw) for d, raw in per_doc.items()} for t, per_doc in tf.items()}

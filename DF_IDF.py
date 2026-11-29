"""
  DF  = number of documents that contain the term
  IDF = log10(N / DF)
"""
import math

def compute_df(index):
   
    return {t: len(postings) for t, postings in index.items()}


def compute_idf(df, n_docs):
    return { t:
             math.log10(n_docs / d) for t, d in df.items()}

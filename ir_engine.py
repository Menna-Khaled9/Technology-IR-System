"""
ir_engine.py  -  coordinator of the IR project (Technology version)

This file no longer contains the calculations. It keeps the data (docs, index, matrices) and
calls one module per concern, in the order of the project:

  STEP 1  document_loader.py     find / read d1.txt ... dN.txt         (+ tokenizer.py)
  STEP 2  positional_index.py    build the positional index            (spark_index.py = Spark job)
  STEP 3  term_frequency.py      raw TF, weighted TF
          document_frequency.py  DF, IDF
          tfidf.py               TF-IDF, vector lengths, normalized TF-IDF
  STEP 4  phrase_query.py        phrase matching with positions
          boolean_query.py       parse + AND / AND NOT / OR
          ranking.py             query vector, similarity, ranking
          report.py              full text report

app.py only talks to IREngine, so the GUI code does not change.
"""
from boolean_query import evaluate_boolean, parse_query
from DF_IDF import compute_df, compute_idf
from document_loader import find_txt_folders, natural_key, read_documents
from phrase_query import phrase_match
from positional_index import build_positional_index
from ranking import build_query_vector, compute_similarity, rank_documents
from report import build_report
from TF import compute_tf, compute_weighted_tf
from TF_IDF import compute_normalized, compute_tfidf, compute_vector_lengths
from tokenizer import tokenize

# names re-exported so that `from ir_engine import find_txt_folders, natural_key, ...` keeps working
__all__ = ["IREngine", "find_txt_folders", "natural_key", "read_documents", "tokenize"]


class IREngine:       #create objects to use the in any methods in the class
    def __init__(self):
        self.docs = {}  # doc_id -> text
        self.doc_ids = []
        self.index = {}  # term -> {doc: [pos]}
        self.terms = []
        self.N = 0
        self.backend = "-"
        self.tf = {}
        self.wtf = {}
        self.df = {}
        self.idf = {}
        self.tfidf = {}
        self.lengths = {}
        self.norm = {}

    # ###############    documents

    def load_documents(self, paths):
        self.docs = read_documents(paths)
        self.doc_ids = list(self.docs.keys())
        self.N = len(self.doc_ids)
        if self.N == 0:
            raise ValueError("No documents were loaded.")

    # -#############  positional index 

    def build_index(self, use_spark=True, strip_punct=False):
        self.index, self.backend = build_positional_index(self.docs, use_spark, strip_punct)
        self.terms = sorted(self.index)
        self.compute_statistics()

    ###############   TF, DF, IDF, TF-IDF, vector lengths, normalized tf_idf 
    def compute_statistics(self):
        self.tf = compute_tf(self.index, self.terms, self.doc_ids)
        self.wtf = compute_weighted_tf(self.tf)
        self.df = compute_df(self.index)
        self.idf = compute_idf(self.df, self.N)
        self.tfidf = compute_tfidf(self.wtf, self.idf)
        self.lengths = compute_vector_lengths(self.tfidf, self.terms, self.doc_ids)
        self.norm = compute_normalized(self.tfidf, self.lengths, self.terms, self.doc_ids)

    ##################   queries 
    def phrase_match(self, phrase, strip_punct=False):
        return phrase_match(self.index, phrase, strip_punct)

    @staticmethod
    def parse_query(q):
        return parse_query(q)

    def search(self, query, strip_punct=False):
        """
        Returns dict with: type, operands, matches{doc:[starts]}, qvec (rows), q_length,
        similarity{doc:score}, ranking[list], phrase_len
        """
        ops = parse_query(query)
        matched, positions, positive_phrases = evaluate_boolean(self.index, ops, strip_punct)
        rows, q_len = build_query_vector(positive_phrases, self.idf, strip_punct)
        sim = compute_similarity(rows, self.norm, matched)
        return {
            "type": "Boolean" if len(ops) > 1 else "Phrase",
            "operands": ops,
            "matches": {d: positions.get(d, []) for d in matched},
            "qvec": rows,
            "q_length": q_len,
            "similarity": sim,
            "ranking": rank_documents(matched, sim),
            "phrase_len": len(tokenize(ops[0][1], strip_punct)),
        }

    ##############      helpers for display / export -
    def vocabulary_table(self):
        return [(t, self.df[t], self.idf[t]) for t in self.terms]

    def report_text(self, last_result=None, last_query=None):
        return build_report(self, last_result, last_query)

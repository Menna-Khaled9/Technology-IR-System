"""
spark_index.py  -  STEP 2 (Part A): the Apache Spark positional-index job

This is the ONLY file that needs pyspark. positional_index.py imports it lazily, so the rest
of the project still works (with the pure-Python fallback) when Spark / Java is not installed.
"""
import os
import sys

from pyspark.sql import SparkSession


def get_spark():  # Create or reuse a local Spark session

    # make workers use the same Python as the GUI (important on Windows)
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

    return (
        SparkSession.builder.master("local[*]")  # spark works in local mode using all the available CPU cores
        .appName("IR-Positional-Index")
        .getOrCreate()
    )


def build_positional_index_spark(docs, strip_punct=False):
    """
    Spark job:
        (doc_id, text)
          --flatMap-->  ((term, doc_id), position)
          --groupByKey-> ((term, doc_id), [positions])
          --map-------->  (term, (doc_id, [positions]))
          --groupByKey-> (term, [(doc_id,[positions]), ...])
    Returns {term: {doc_id: [positions]}}
    """

    #parallelize()	Converts documents into an RDD divided into partitions
#flatMap()	Extracts words and their positions
#groupByKey()	Groups positions belonging to the same term and document
#map()	Transforms the data structure
#collect()	Returns the final results to Python

    spark = get_spark()                         
    sc = spark.sparkContext
    def emit(item):
        import re as _re

        doc_id, text = item
        text = text.lower()
        if strip_punct:
            text = _re.sub(r"[^\w\s]", " ", text)
        for pos, tok in enumerate(text.split(), start=1):  # 1-based positions
            yield ((tok, doc_id), pos)

    rdd = sc.parallelize(list(docs.items()), max(1, min(len(docs), 8)))
    per_term_doc = rdd.flatMap(emit).groupByKey().mapValues(lambda ps: sorted(ps))
    per_term = (
        per_term_doc.map(lambda kv: (kv[0][0], (kv[0][1], kv[1])))
        .groupByKey()
        .mapValues(list)
        .collect()
    )
    index = {}
    for term, postings in per_term:
        index[term] = {d: pos for d, pos in postings}
    return index


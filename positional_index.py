from tokenize import tokenize

def build_positional_index(docs, use_spark=True, strip_punct=False):
    try:
        from spark_index import build_positional_index_spark

        return (
            build_positional_index_spark(docs, strip_punct), "Apache Spark (RDD)" )

    except Exception as exc:
        raise RuntimeError( f"Apache Spark is not available or failed to build the index: {exc}"  )


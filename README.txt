PROJECT FILE MAP (all files live in the same folder as app.py)

app.py                  GUI (unchanged) - talks only to IREngine
ir_engine.py            coordinator: keeps the data, calls the modules below in order

STEP 1  document_loader.py     natural_key, find_txt_folders, read_documents
        tokenizer.py           tokenize (lowercase + whitespace, optional punctuation strip)
STEP 2  positional_index.py    build_positional_index (Spark first, Python fallback)
        spark_index.py         the Apache Spark RDD job  (the only file that imports pyspark)
STEP 3  term_frequency.py      raw TF, weighted TF = 1 + log10(TF)
        document_frequency.py  DF, IDF = log10(N / DF)
        tfidf.py               TF-IDF, document vector lengths, normalized TF-IDF
STEP 4  phrase_query.py        phrase matching using positions
        boolean_query.py       parse_query, AND / AND NOT / OR
        ranking.py             query vector, similarity scores, ranking
        report.py              full text report export

verify_against_reference.py    checks the results against the project PDF
technology_dataset/            d1.txt ... d10.txt

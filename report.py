from document_loader import natural_key


def build_report(eng, last_result=None, last_query=None):
    """eng: an IREngine that already has its index and statistics built."""
    L = []
    w = L.append
    w("INFORMATION STORAGE AND RETRIEVAL - TECHNOLOGY VERSION REPORT")
    w("Backend: %s | N = %d documents\n" % (eng.backend, eng.N))
    w("== DOCUMENTS ==")
    for d in eng.doc_ids:
        w("%s: %s (%d words)" % (d, eng.docs[d], len(eng.docs[d].split())))
    w("\n== POSITIONAL INDEX ==")
    for t in eng.terms:
        w("%s  " % t + "; ".join(
            "%s: %s" % (d, ", ".join(map(str, p)))
            for d, p in sorted(eng.index[t].items(), key=lambda x: natural_key(x[0]))))

    def matrix(title, data, fmt):
        w("\n== %s ==" % title)
        w("%-14s" % "term" + "".join("%9s" % d for d in eng.doc_ids))
        for t in eng.terms:
            w("%-14s" % t + "".join(("%9s" % ("0" if not data[t][d] else fmt % data[t][d]))
                                     for d in eng.doc_ids))

    matrix("RAW TF", eng.tf, "%d")
    matrix("WEIGHTED TF = 1+log10(TF)", eng.wtf, "%.4f")
    w("\n== DF and IDF = log10(N/DF) ==")
    for t in eng.terms:
        w("%-14s DF=%-3d IDF=%.4f" % (t, eng.df[t], eng.idf[t]))
    matrix("TF-IDF", eng.tfidf, "%.4f")
    w("\n== DOCUMENT VECTOR LENGTHS ==")
    for d in eng.doc_ids:
        w("%-5s %.4f" % (d, eng.lengths[d]))
    matrix("NORMALIZED TF-IDF", eng.norm, "%.4f")
    if last_result:
        r = last_result
        w("\n== QUERY: %s ==" % last_query)
        w("Type: %s | query vector length = %.6f" % (r["type"], r["q_length"]))
        for x in r["qvec"]:
            w("  %-12s wTF=%.4f tf-idf=%.4f normalized=%.4f" % (x["term"], x["wtf"], x["tfidf"], x["norm"]))
        for d in r["ranking"]:
            w("  %-5s similarity=%.4f" % (d, r["similarity"][d]))
        w("Ranking: " + (" > ".join(r["ranking"]) if r["ranking"] else "(no matches)"))
    return "\n".join(L)

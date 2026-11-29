import os
import re


# 1. sorting documents with natural sort: d1, d2, d3, ..., d10 (not d1, d10, d2)
def natural_key(name):  # d2 < d10 (natural sort instead of alphabetical)
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r"(\d+)", name)]


def find_txt_folders(root):
    
    found = {}
    for folder, _dirs, files in os.walk(root):
        txts = [f for f in files if f.lower().endswith(".txt")]
        if txts:
            found[folder] = sorted(txts, key=natural_key)
    return found


# read docs
def read_documents(paths):
    docs = {}
    for p in sorted(paths, key=lambda x: natural_key(os.path.basename(x))):    ###os.path.basename(x) : find file name name only without its path name
        doc_id = os.path.splitext(os.path.basename(p))[0]
        for enc in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
            try:
                with open(p, "r", encoding=enc) as fh:
                    docs[doc_id] = fh.read().strip()
                break
            except UnicodeDecodeError:
                continue
    return docs

import re      #Regular Expression library

def tokenize(text, strip_punct=False):
    # if true , punctuation marks are removed and replaced by blank white space)
    text = text.lower()
    if strip_punct:
        # re.sub(   pattern,   replacement,   text) 
        # r = raw string 
        text = re.sub(r"[^\w\s]", "  ", text)   #any character that is NOT a letter, number, underscore, or whitespace
    return text.split()
                                              # \w : Letters, numbers, and underscores
                                              # \s: Whitespace
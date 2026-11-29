import csv
import os
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from ir_engine import IREngine, find_txt_folders, natural_key

DEFAULT_PATH = r"C:\Users\ahmed khaled\Downloads\project_datasets_Fall2026_IR\project_datasets_Fall2026\2. Technology"

ASSIGNED_QUERIES = [
    "machine learning",
    "data science",
    "machine learning AND data science",
    "machine learning AND NOT data science",
]

PAGES = [
    ("docs", "Documents", "Select the dataset, load the files and build the index"),
    ("index", "Positional Index", "term  \u2192  { document : 1-based positions }"),
    ("tf", "Term Frequency", "Raw TF and weighted TF = 1 + log10(TF)"),
    ("dfidf", "DF / IDF", "DF = documents containing the term   |   IDF = log10(N / DF)"),
    ("tfidf", "TF-IDF", "TF-IDF = weighted TF \u00d7 IDF"),
    ("len", "Vector Lengths", "length = sqrt( \u03a3 TF-IDF\u00b2 ) for every document"),
    ("norm", "Normalized TF-IDF", "TF-IDF \u00f7 document vector length"),
    ("query", "Queries", "Phrase  |  A AND B  |  A AND NOT B  |  A OR B   \u2014   ranked by cosine similarity"),
]

QUERY_COLS = ("Rank", "Doc", "Start positions", "Token range", "Similarity")
QUERY_WIDTHS = [50, 60, 120, 110, 90]

COLORS = {
    "navy": "#5C4033",       # Deep chocolate brown
    "blue": "#A67C52",       # Warm caramel
    "hover": "#795548",      # Medium brown
    "background": "#F8F3EB", # Creamy beige
    "light": "#EDE0D0",      # Soft beige
    "white": "#FFFEFA",      # Warm off-white
    "text": "#3E3028",       # Dark coffee
    "muted": "#9A8978",      # Taupe
    "border": "#E4D8C9",     # Beige border
    "accent": "#C49A6C",     # Golden tan
    "even": "#F2EADF",       # Light sand
}

def fmt(value, integer=False):
    if integer:
        return str(int(value)) if value else "0"
    return "0" if not value else "%.4f" % value


# =========================================================
# Reusable widgets
# =========================================================

class DataTable(ttk.Frame):
    """Treeview with live filter, sortable headers, copy menu and CSV export."""

    def __init__(self, parent, empty_text="No data yet.", export_name="table.csv"):
        super().__init__(parent)
        self.columns, self.rows, self.visible = [], [], []
        self.sort_col, self.sort_rev = None, False
        self.export_name = export_name
        self.on_select = None

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Filter:").pack(side="left")
        self.filter_var = tk.StringVar()
        self.entry = ttk.Entry(bar, textvariable=self.filter_var, width=28)
        self.entry.pack(side="left", padx=6)
        self.filter_var.trace_add("write", lambda *_: self.refresh())
        ttk.Button(bar, text="Clear", style="Ghost.TButton",
                   command=lambda: self.filter_var.set("")).pack(side="left")
        ttk.Button(bar, text="Export CSV", style="Ghost.TButton",
                   command=self.export).pack(side="right")
        self.count = ttk.Label(bar, style="Muted.TLabel")
        self.count.pack(side="right", padx=12)

        box = ttk.Frame(self)
        box.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(box, show="headings")
        vs = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        hs = ttk.Scrollbar(box, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        self.tree.tag_configure("odd", background=COLORS["white"])
        self.tree.tag_configure("even", background=COLORS["even"])

        self.empty = tk.Label(box, text=empty_text, bg=COLORS["white"], fg=COLORS["muted"],
                              font=("Segoe UI", 11))
        self.empty.place(relx=0.5, rely=0.5, anchor="center")

        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="Copy row", command=self.copy_row)
        self.menu.add_command(label="Copy table", command=self.copy_all)
        self.tree.bind("<Button-3>", self._popup)
        self.tree.bind("<<TreeviewSelect>>", self._selected)

    def set_data(self, columns, rows, widths=None, left=(0,)):
        self.columns = list(columns)
        self.rows = [list(r) for r in rows]
        self.sort_col = None
        self.tree["columns"] = self.columns
        for i, c in enumerate(self.columns):
            self.tree.heading(c, text=c, command=lambda c=c: self.sort_by(c))
            self.tree.column(c, width=(widths[i] if widths else 110), minwidth=50,
                             anchor="w" if i in left else "center")
        self.refresh()

    def refresh(self):
        q = self.filter_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        self.visible = [r for r in self.rows if not q or any(q in str(c).lower() for c in r)]
        for i, r in enumerate(self.visible):
            self.tree.insert("", "end", values=r, tags=("even" if i % 2 else "odd",))
        self.count.config(text="%d of %d rows" % (len(self.visible), len(self.rows)))
        if self.rows:
            self.empty.place_forget()
        else:
            self.empty.place(relx=0.5, rely=0.5, anchor="center")

    def sort_by(self, col):
        idx = self.columns.index(col)
        self.sort_rev = (not self.sort_rev) if self.sort_col == col else False
        self.sort_col = col

        def key(r):
            v = str(r[idx])
            try:
                return (0, float(v), [])
            except ValueError:
                return (1, 0.0, natural_key(v))

        self.rows.sort(key=key, reverse=self.sort_rev)
        for c in self.columns:
            arrow = (" \u25BC" if self.sort_rev else " \u25B2") if c == col else ""
            self.tree.heading(c, text=c + arrow)
        self.refresh()

    def _selected(self, _event):
        sel = self.tree.selection()
        if sel and self.on_select:
            self.on_select(self.tree.item(sel[0], "values"))

    def _popup(self, event):
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.selection_set(row)
            self.menu.tk_popup(event.x_root, event.y_root)

    def copy_row(self):
        sel = self.tree.selection()
        if sel:
            self.clipboard_clear()
            self.clipboard_append("\t".join(map(str, self.tree.item(sel[0], "values"))))

    def copy_all(self):
        lines = ["\t".join(self.columns)] + ["\t".join(map(str, r)) for r in self.visible]
        self.clipboard_clear()
        self.clipboard_append("\n".join(lines))

    def export(self):
        if not self.rows:
            messagebox.showinfo("Info", "There is nothing to export yet.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=self.export_name,
                                            filetypes=[("CSV files", "*.csv")])
        if path:
            with open(path, "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow(self.columns)
                w.writerows(self.visible)


class BarChart(tk.Canvas):
    """Horizontal bar chart of the similarity scores (top 10 documents)."""

    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["white"], highlightthickness=1,
                         highlightbackground=COLORS["border"], height=200)
        self.items = []
        self.bind("<Configure>", lambda _e: self.draw())

    def set_items(self, items):
        self.items = items
        self.draw()

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        self.create_text(12, 10, anchor="nw", text="Similarity scores",
                         font=("Segoe UI", 10, "bold"), fill=COLORS["navy"])
        if not self.items:
            self.create_text(w / 2, h / 2, text="Run a query to see the ranking chart",
                             fill=COLORS["muted"], font=("Segoe UI", 10))
            return
        shown = self.items[:10]
        top = 38
        row_h = min(30, max(14, (h - top - 8) / len(shown)))
        maxv = max(v for _l, v in shown) or 1.0
        x0 = 64
        span = max(40, w - x0 - 80)
        for i, (label, val) in enumerate(shown):
            y = top + i * row_h
            bw = max(3, span * val / maxv)
            shade = COLORS["blue"] if i else COLORS["accent"]
            self.create_text(12, y + row_h / 2, anchor="w", text=label,
                             font=("Segoe UI", 9, "bold"), fill=COLORS["text"])
            self.create_rectangle(x0, y + 3, x0 + bw, y + row_h - 3, fill=shade, outline="")
            self.create_text(x0 + bw + 6, y + row_h / 2, anchor="w", text="%.4f" % val,
                             font=("Segoe UI", 9), fill=COLORS["text"])


# =========================================================
# Main application
# =========================================================

class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Information Retrieval - Technology")
        self.geometry("1280x780")
        self.minsize(1050, 650)

        self.eng = IREngine()
        self.files = []
        self.last_result = None
        self.last_query = None
        self.output_dir = None
        self.built = False
        self.current = "docs"
        self.history = list(ASSIGNED_QUERIES)

        self.pages, self.nav, self.tables = {}, {}, {}

        self._setup_style()
        self._build_ui() 
        self._bind_keys()
        self.show_page("docs")

    # -----------------------------------------------------
    # Style
    # -----------------------------------------------------

    def _setup_style(self):
        C = COLORS
        self.configure(bg=C["background"])
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("TFrame", background=C["background"])
        s.configure("TLabel", background=C["background"], foreground=C["text"], font=("Segoe UI", 10))
        s.configure("Muted.TLabel", foreground=C["muted"], font=("Segoe UI", 9))
        s.configure("TLabelframe", background=C["background"], bordercolor=C["border"])
        s.configure("TLabelframe.Label", background=C["background"], foreground=C["navy"],
                    font=("Segoe UI", 10, "bold"))
        s.configure("TCheckbutton", background=C["background"], font=("Segoe UI", 10))
        s.configure("TButton", font=("Segoe UI", 9, "bold"), padding=7,
                    background=C["blue"], foreground="white", borderwidth=0)
        s.map("TButton", background=[("active", C["navy"]), ("disabled", "#B9C9C6")])
        s.configure("Accent.TButton", background=C["accent"], foreground=C["navy"])
        s.map("Accent.TButton", background=[("active", "#C29443"), ("disabled", "#E6D9BC")])
        s.configure("Ghost.TButton", background=C["light"], foreground=C["navy"], padding=5)
        s.map("Ghost.TButton", background=[("active", "#CFE3DF")])
        s.configure("Chip.TButton", background=C["white"], foreground=C["blue"], padding=5,
                    bordercolor=C["border"], borderwidth=1)
        s.map("Chip.TButton", background=[("active", C["light"])])
        s.configure("Treeview", rowheight=27, font=("Segoe UI", 9), background="white",
                    fieldbackground="white", bordercolor=C["border"])
        s.map("Treeview", background=[("selected", C["blue"])],
              foreground=[("selected", "white")])
        s.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background=C["light"],
                    foreground=C["navy"], padding=7)
        s.configure("TEntry", padding=5)
        s.configure("TCombobox", padding=5)
        s.configure("TProgressbar", troughcolor=C["light"], background=C["accent"], thickness=8)
        s.configure("TPanedwindow", background=C["background"])

    # -----------------------------------------------------
    # UI skeleton
    # -----------------------------------------------------

    def _build_ui(self):
        C = COLORS

        header = tk.Frame(self, bg=C["navy"], height=80)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="INFORMATION RETRIEVAL SYSTEM", bg=C["navy"], fg="white",
                 font=("Segoe UI", 18, "bold")).pack(anchor="w", padx=22, pady=(12, 0))
        tk.Label(header, text="Technology Domain  |  Spark Positional Index & Ranked Retrieval",
                 bg=C["navy"], fg="#DCE8F5", font=("Segoe UI", 10)).pack(anchor="w", padx=23)
        self.badge = tk.Label(header, text="  No index yet  ", bg=C["hover"], fg="#CFE3E0",
                              font=("Segoe UI", 9, "bold"), pady=4)
        self.badge.place(relx=1.0, x=-22, rely=0.5, anchor="e")

        # status bar (bottom)
        bottom = tk.Frame(self, bg=C["light"])
        bottom.pack(side="bottom", fill="x")
        self.status = tk.StringVar(value="Step 1: select and load your documents.")
        tk.Label(bottom, textvariable=self.status, bg=C["light"], fg=C["text"],
                 font=("Segoe UI", 9), anchor="w", padx=12, pady=7).pack(side="left", fill="x", expand=True)
        self.progress = ttk.Progressbar(bottom, mode="indeterminate", length=160)

        body = tk.Frame(self, bg=C["background"])
        body.pack(fill="both", expand=True)

        # ---------- left sidebar ----------
        side = tk.Frame(body, bg=C["navy"], width=230)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="SECTIONS", bg=C["navy"], fg="#7FA9A5",
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x", padx=18, pady=(18, 6))
        for n, (key, title, _sub) in enumerate(PAGES, 1):
            self._make_nav_item(side, key, title)

        tk.Frame(side, bg=C["hover"], height=1).pack(fill="x", padx=14, pady=14)
        tk.Label(side, text="QUICK ACTIONS", bg=C["navy"], fg="#7FA9A5",
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x", padx=18, pady=(0, 6))
        for text, cmd in (("Export report (.txt)", self.export_report),
                          ("Open output folder", self.open_output_folder)):
            b = tk.Label(side, text=text, bg=C["hover"], fg="white", font=("Segoe UI", 9, "bold"),
                         cursor="hand2", pady=8)
            b.pack(fill="x", padx=16, pady=3)
            b.bind("<Button-1>", lambda _e, c=cmd: c())
            b.bind("<Enter>", lambda _e, w=b: w.config(bg=COLORS["blue"]))
            b.bind("<Leave>", lambda _e, w=b: w.config(bg=COLORS["hover"]))

        # ---------- content ----------
        self.content = tk.Frame(body, bg=C["background"])
        self.content.pack(side="left", fill="both", expand=True)

        top = tk.Frame(self.content, bg=C["background"])
        top.pack(fill="x", padx=18, pady=(14, 4))
        self.page_title = tk.Label(top, bg=C["background"], fg=C["navy"], anchor="w",
                                   font=("Segoe UI", 16, "bold"))
        self.page_title.pack(anchor="w")
        self.page_sub = tk.Label(top, bg=C["background"], fg=C["muted"], anchor="w",
                                 font=("Segoe UI", 9))
        self.page_sub.pack(anchor="w")

        self.stage = tk.Frame(self.content, bg=C["background"])
        self.stage.pack(fill="both", expand=True, padx=18, pady=(4, 12))

        for key, _t, _s in PAGES:
            self.pages[key] = ttk.Frame(self.stage)

        self._build_docs_page(self.pages["docs"])
        self._build_tf_page(self.pages["tf"])
        for key, name in (("index", "positional_index.csv"), ("dfidf", "df_idf.csv"),
                          ("tfidf", "tfidf.csv"), ("len", "vector_lengths.csv"),
                          ("norm", "normalized_tfidf.csv")):
            t = DataTable(self.pages[key], "Build the index first (Documents section).", name)
            t.pack(fill="both", expand=True)
            self.tables[key] = t
        self._build_query_page(self.pages["query"])

    # -----------------------------------------------------
    # Sidebar navigation
    # -----------------------------------------------------

    def _make_nav_item(self, parent, key, title):
        C = COLORS
        row = tk.Frame(parent, bg=C["navy"], cursor="hand2")
        row.pack(fill="x")
        bar = tk.Frame(row, width=4, bg=C["navy"])
        bar.pack(side="left", fill="y")
        lbl = tk.Label(row, anchor="w", bg=C["navy"], fg="#CFE3E0", font=("Segoe UI", 10, "bold"),
                       padx=14, pady=10)
        lbl.pack(side="left", fill="x", expand=True)
        for w in (row, lbl, bar):
            w.bind("<Button-1>", lambda _e, k=key: self.show_page(k))
            w.bind("<Enter>", lambda _e, k=key: self._nav_hover(k, True))
            w.bind("<Leave>", lambda _e, k=key: self._nav_hover(k, False))
        self.nav[key] = {"row": row, "bar": bar, "lbl": lbl, "title": title}
        self._nav_text(key)

    def _nav_text(self, key):
        ready = key in ("docs", "query") or self.built
        if key == "docs":
            ready = bool(self.files)
        if key == "query":
            ready = self.built
        dot = "\u25CF" if ready else "\u25CB"
        n = [k for k, _t, _s in PAGES].index(key) + 1
        self.nav[key]["lbl"].config(text="%s   %s" % (dot, self.nav[key]["title"]))
        self.nav[key]["num"] = n

    def _paint_nav(self, key, bg, fg, bar):
        n = self.nav[key]
        n["row"].config(bg=bg)
        n["lbl"].config(bg=bg, fg=fg)
        n["bar"].config(bg=bar)

    def _nav_hover(self, key, inside):
        if key == self.current:
            return
        if inside:
            self._paint_nav(key, COLORS["hover"], "white", COLORS["hover"])
        else:
            self._paint_nav(key, COLORS["navy"], "#CFE3E0", COLORS["navy"])

    def show_page(self, key):
        self.current = key
        for k, page in self.pages.items():
            page.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        for k, _t, _s in PAGES:
            if k == key:
                self._paint_nav(k, COLORS["blue"], "white", COLORS["accent"])
                self.page_title.config(text=_t)
                self.page_sub.config(text=_s)
            else:
                self._paint_nav(k, COLORS["navy"], "#CFE3E0", COLORS["navy"])

    def _refresh_nav(self):
        for k, _t, _s in PAGES:
            self._nav_text(k)

    # -----------------------------------------------------
    # Small helpers
    # -----------------------------------------------------

    def _card(self, parent, title):
        C = COLORS
        f = tk.Frame(parent, bg=C["white"], highlightthickness=1, highlightbackground=C["border"],
                     padx=16, pady=9)
        tk.Label(f, text=title.upper(), bg=C["white"], fg=C["muted"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        var = tk.StringVar(value="\u2013")
        tk.Label(f, textvariable=var, bg=C["white"], fg=C["navy"],
                 font=("Segoe UI", 17, "bold")).pack(anchor="w")
        return f, var

    def toast(self, message):
        """Small non-blocking message in the bottom-right corner."""
        t = tk.Label(self.content, text="  " + message + "  ", bg=COLORS["navy"], fg="white",
                     font=("Segoe UI", 10, "bold"), pady=9)
        t.place(relx=1.0, rely=1.0, x=-20, y=-16, anchor="se")
        t.lift()
        self.after(3600, t.destroy)

    def _preview_text(self, parent, height=10):
        box = ttk.Frame(parent)
        txt = tk.Text(box, wrap="word", height=height, font=("Segoe UI", 10), bg="white", fg=COLORS["text"],
                      padx=10, pady=8, relief="flat", highlightthickness=1,
                      highlightbackground=COLORS["border"])
        sb = ttk.Scrollbar(box, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        txt.tag_configure("hit", background=COLORS["accent"], foreground=COLORS["navy"],
                          font=("Segoe UI", 10, "bold"))
        return box, txt

    def _show_doc(self, widget, doc, starts=(), length=1):
        """Fill a preview Text with a document and highlight matched token ranges."""
        text = self.eng.docs.get(doc, "")
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        if starts:
            processed = text.lower()
            if self.strip_punct.get():
                processed = re.sub(r"[^\w\s]", " ", processed)
            spans = [m.span() for m in re.finditer(r"\S+", processed)]
            for s in starts:
                a, b = s - 1, s - 1 + length - 1
                if 0 <= a < len(spans) and b < len(spans):
                    widget.tag_add("hit", "1.0+%dc" % spans[a][0], "1.0+%dc" % spans[b][1])
        widget.config(state="disabled")

    # -----------------------------------------------------
    # Documents page
    # -----------------------------------------------------

    def _build_docs_page(self, page):
        cards = ttk.Frame(page)
        cards.pack(fill="x", pady=(0, 8))
        self.cards = {}
        for i, name in enumerate(("Documents", "Unique terms", "Total words")):
            f, var = self._card(cards, name)
            f.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 8, 0))
            cards.columnconfigure(i, weight=1, uniform="c")
            self.cards[name] = var

        selection = ttk.LabelFrame(page, text="Dataset Selection", padding=10)
        selection.pack(fill="x", pady=5)
        ttk.Label(selection, text="Folder path:").grid(row=0, column=0)
        self.path_var = tk.StringVar(value=DEFAULT_PATH)
        ttk.Entry(selection, textvariable=self.path_var).grid(row=0, column=1, padx=8, sticky="ew")
        ttk.Button(selection, text="Browse", command=self.browse_folder).grid(row=0, column=2, padx=3)
        ttk.Button(selection, text="Pick Files", command=self.pick_files).grid(row=0, column=3, padx=3)
        selection.columnconfigure(1, weight=1)

        actions = ttk.LabelFrame(page, text="Processing", padding=10)
        actions.pack(fill="x", pady=5)
        ttk.Button(actions, text="Load Documents", command=self.load_from_path).pack(side="left", padx=4)
        self.btn_build = ttk.Button(actions, text="Build Index & Calculate", style="Accent.TButton",
                                    command=self.build, state="disabled")
        self.btn_build.pack(side="left", padx=8)
        self.use_spark = tk.BooleanVar(value=True)
        self.strip_punct = tk.BooleanVar(value=False)
      #  ttk.Checkbutton(actions, text="Use Apache Spark", variable=self.use_spark).pack(side="left", padx=(18, 6))
      #  ttk.Checkbutton(actions, text="Strip punctuation", variable=self.strip_punct).pack(side="left", padx=6)

        # preview is packed first (fixed height, bottom) so the table always keeps its space
        lower = ttk.Frame(page)
        lower.pack(side="bottom", fill="x")
        self.preview_title = ttk.Label(lower, text="Document preview  (select a row above)",
                                       font=("Segoe UI", 10, "bold"))
        self.preview_title.pack(anchor="w", pady=(6, 3))
        box, self.docs_preview = self._preview_text(lower, height=5)
        box.pack(fill="x")
        self.docs_preview.config(state="disabled")

        self.docs_table = DataTable(page, "Load a folder to see its documents.", "documents.csv")
        self.docs_table.pack(fill="both", expand=True, pady=(6, 0))
        self.docs_table.on_select = lambda v: self._docs_selected(v)

    def _docs_selected(self, values):
        doc = str(values[0])
        self.preview_title.config(text="Document preview  \u2014  %s" % doc)
        self._show_doc(self.docs_preview, doc)

    # -----------------------------------------------------
    # TF page (with view switch)
    # -----------------------------------------------------

    def _build_tf_page(self, page):
        bar = ttk.Frame(page)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Show:").pack(side="left")
        self.tf_mode = tk.StringVar(value="both")
        for text, val in (("Raw TF", "raw"), ("Weighted TF", "weighted"), ("Both", "both")):
            ttk.Radiobutton(bar, text=text, value=val, variable=self.tf_mode,
                            command=self._fill_tf).pack(side="left", padx=8)
        t = DataTable(page, "Build the index first (Documents section).", "tf.csv")
        t.pack(fill="both", expand=True)
        self.tables["tf"] = t

    def _fill_tf(self):
        e = self.eng
        if not e.terms:
            return
        ids, mode = e.doc_ids, self.tf_mode.get()
        cols, rows = ["Term"], []
        if mode in ("raw", "both"):
            cols += ["%s raw" % d for d in ids] if mode == "both" else list(ids)
        if mode in ("weighted", "both"):
            cols += ["%s weighted" % d for d in ids] if mode == "both" else list(ids)
        for t in e.terms:
            r = [t]
            if mode in ("raw", "both"):
                r += [fmt(e.tf[t][d], True) for d in ids]
            if mode in ("weighted", "both"):
                r += [fmt(e.wtf[t][d]) for d in ids]
            rows.append(r)
        self.tables["tf"].set_data(cols, rows, [140] + [85] * (len(cols) - 1))

    # -----------------------------------------------------
    # Query page
    # -----------------------------------------------------

    def _build_query_page(self, page):
        search = ttk.LabelFrame(page, text="Search Query", padding=10)
        search.pack(fill="x", pady=(0, 5))
        ttk.Label(search, text="Query:").grid(row=0, column=0)
        self.q_var = tk.StringVar(value=ASSIGNED_QUERIES[0])
        self.q_combo = ttk.Combobox(search, textvariable=self.q_var, values=self.history)
        self.q_combo.grid(row=0, column=1, padx=8, sticky="ew")
        self.q_combo.bind("<Return>", lambda _e: self.run_query())
        self.q_combo.bind("<<ComboboxSelected>>", lambda _e: self.run_query())
        ttk.Button(search, text="Run Query", style="Accent.TButton",
                   command=self.run_query).grid(row=0, column=2)
        ttk.Button(search, text="Clear", style="Ghost.TButton",
                   command=lambda: self.q_var.set("")).grid(row=0, column=3, padx=(6, 0))
        search.columnconfigure(1, weight=1)

        chips = ttk.Frame(search)
        chips.grid(row=1, column=1, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Label(chips, text="Assigned:", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        for q in ASSIGNED_QUERIES:
            ttk.Button(chips, text=q, style="Chip.TButton",
                       command=lambda q=q: self._quick(q)).pack(side="left", padx=3)

        pane = ttk.PanedWindow(page, orient="horizontal")
        pane.pack(fill="both", expand=True)

        left = ttk.Frame(pane)
        ttk.Label(left, text="Matching documents & ranking",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(2, 4))


               
        # details box is packed first (at the bottom) so the table can never squeeze it out
        self.q_info = tk.Text(left, height=9, font=("Consolas", 10), bg="white", fg=COLORS["text"],
                              padx=8, pady=6, relief="flat", highlightthickness=1, wrap="none",
                              highlightbackground=COLORS["border"])
        self.q_info.pack(side="bottom", fill="x")
        ttk.Label(left, text="Query details", font=("Segoe UI", 10, "bold")).pack(
            side="bottom", anchor="w", pady=(8, 3))
        self.q_table = DataTable(left, "Run a query to see results.", "query_results.csv")
        self.q_table.pack(fill="both", expand=True)
        self.q_table.set_data(QUERY_COLS, [], QUERY_WIDTHS, left=())
        self.q_table.on_select = self._result_selected

        right = ttk.Frame(pane)
        self.chart = BarChart(right)
        self.chart.pack(fill="x", pady=(2, 8))
        self.q_prev_title = ttk.Label(right, text="Document preview  (select a result)",
                                      font=("Segoe UI", 10, "bold"))
        self.q_prev_title.pack(anchor="w", pady=(0, 3))
        box, self.q_preview = self._preview_text(right)
        box.pack(fill="both", expand=True)
        self.q_preview.config(state="disabled")

        pane.add(left, weight=4)
        pane.add(right, weight=3)

    # -----------------------------------------------------
    # Keyboard shortcuts
    # -----------------------------------------------------

    def _bind_keys(self):
        self.bind("<Control-o>", lambda _e: self.browse_folder())
        self.bind("<Control-l>", lambda _e: self.load_from_path())
        self.bind("<Control-b>", lambda _e: self.build())
        self.bind("<Control-f>", self._focus_filter)
        for n, (key, _t, _s) in enumerate(PAGES, 1):
            self.bind("<Control-Key-%d>" % n, lambda _e, k=key: self.show_page(k))

    def _focus_filter(self, _event=None):
        table = self.docs_table if self.current == "docs" else \
            self.q_table if self.current == "query" else self.tables.get(self.current)
        if table:
            table.entry.focus_set()
            table.entry.select_range(0, "end")

    # -----------------------------------------------------
    # Load documents
    # -----------------------------------------------------

    def browse_folder(self):
        path = filedialog.askdirectory()
        if path:
            self.path_var.set(path)
            self.load_from_path()

    def pick_files(self):
        files = filedialog.askopenfilenames(filetypes=[("Text files", "*.txt")])
        if files:
            self.files = sorted(files, key=lambda x: natural_key(os.path.basename(x)))
            self._after_files_selected()

    def load_from_path(self):
        root = self.path_var.get().strip().strip('"')
        if not root:
            messagebox.showinfo("Info", "Please select a dataset folder.")
            return
        if not os.path.exists(root):
            messagebox.showerror("Error", "Dataset path does not exist.")
            return

        if os.path.isfile(root):
            self.files = [root]
        else:
            folders = find_txt_folders(root)
            if not folders:
                messagebox.showerror("Error", "No .txt files found.")
                return
            tech = [f for f in folders if "tech" in os.path.basename(f).lower()]
            if root in folders and len(folders) == 1:
                chosen = root
            elif len(tech) == 1:
                chosen = tech[0]
            elif len(folders) == 1:
                chosen = next(iter(folders))
            else:
                chosen = self._choose_folder(folders)
            if not chosen:
                return
            self.files = [os.path.join(chosen, f) for f in folders[chosen]]
            self.path_var.set(chosen)

        self._after_files_selected()

    def _choose_folder(self, folders):
        win = tk.Toplevel(self)
        win.title("Choose Dataset Folder")
        win.grab_set()
        ttk.Label(win, text="Select the Technology dataset folder:").pack(padx=10, pady=8)
        names = sorted(folders)
        lb = tk.Listbox(win, width=90, height=min(12, len(names)))
        lb.pack(padx=10)
        for folder in names:
            lb.insert("end", "%s (%d files)" % (folder, len(folders[folder])))
        if names:
            lb.selection_set(0)
        result = {"folder": None}

        def confirm():
            if lb.curselection():
                result["folder"] = names[lb.curselection()[0]]
            win.destroy()

        ttk.Button(win, text="Select", command=confirm).pack(pady=8)
        self.wait_window(win)
        return result["folder"]

    def _after_files_selected(self):
        try:
            self.eng.load_documents(self.files)
        except Exception as exc:
            messagebox.showerror("Load Error", str(exc))
            return

        names = {os.path.splitext(os.path.basename(f))[0]: os.path.basename(f) for f in self.files}
        rows = []
        for doc in self.eng.doc_ids:
            text = self.eng.docs[doc]
            short = text if len(text) <= 180 else text[:177] + "..."
            rows.append([doc, names.get(doc, ""), len(text.split()), short.replace("\n", " ")])
        self.docs_table.set_data(("Doc ID", "File", "Words", "Text"), rows, [80, 170, 70, 700], left=(3,))

        self.built = False
        self.cards["Documents"].set(str(self.eng.N))
        self.cards["Total words"].set(str(sum(len(t.split()) for t in self.eng.docs.values())))
        self.cards["Unique terms"].set("\u2013")
      
        self.badge.config(text="  %d documents loaded  " % self.eng.N)
        self.btn_build.config(state="normal")
        self._refresh_nav()
        self.status.set("Loaded %d documents. Ready to build the index (Ctrl+B)." % self.eng.N)
        self.toast("%d documents loaded" % self.eng.N)

    # -----------------------------------------------------
    # Build index and automatically export CSV files
    # -----------------------------------------------------

    def build(self):
        if not self.files:
            messagebox.showinfo("Info", "Load documents first.")
            return
        self.btn_build.config(state="disabled")
        self.status.set("Building index, calculating values and exporting CSV files...")
        self.progress.pack(side="right", padx=12)
        self.progress.start(12)

        use_spark = self.use_spark.get()
        strip = self.strip_punct.get()

        self._build_result = None

        def work():
            try:
                self.eng.build_index(use_spark=use_spark, strip_punct=strip)
                self._build_result = ("ok", self._export_all_csv())
            except Exception as exc:
                self._build_result = ("error", str(exc))

        threading.Thread(target=work, daemon=True).start()
        self.after(100, self._poll_build)

    def _poll_build(self):
        """Runs on the main thread: wait for the worker, then update the widgets safely."""
        if self._build_result is None:
            self.after(100, self._poll_build)
            return
        kind, value = self._build_result
        if kind == "ok":
            self._show_results(value)
        else:
            self._build_error(value)

    def _stop_progress(self):
        self.progress.stop()
        self.progress.pack_forget()

    def _build_error(self, error):
        self._stop_progress()
        messagebox.showerror("Build / Export Error", error)
        self.btn_build.config(state="normal")
        self.status.set("Index building or CSV export failed.")

    # -----------------------------------------------------
    # Automatic CSV export
    # -----------------------------------------------------

    def _export_all_csv(self):
        e = self.eng
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
        os.makedirs(out, exist_ok=True)

        def save(filename, headers, rows):
            with open(os.path.join(out, filename), "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow(headers)
                w.writerows(rows)

        names = {os.path.splitext(os.path.basename(p))[0]: os.path.basename(p) for p in self.files}
        ids = list(e.doc_ids)

        save("documents.csv", ["Document ID", "File Name", "Word Count", "Text"],
             [[d, names.get(d, ""), len(e.docs[d].split()), e.docs[d]] for d in ids])
        save("positional_index.csv", ["Term", "Document ID", "Positions (1-based)"],
             [[t, d, ", ".join(map(str, p))]
              for t in e.terms
              for d, p in sorted(e.index[t].items(), key=lambda x: natural_key(x[0]))])
        save("raw_tf.csv", ["Term"] + ids, [[t] + [int(e.tf[t][d]) for d in ids] for t in e.terms])
        save("weighted_tf.csv", ["Term"] + ids,
             [[t] + [round(float(e.wtf[t][d]), 4) for d in ids] for t in e.terms])
        save("df_idf.csv", ["Term", "Document Frequency (DF)", "Inverse Document Frequency (IDF)"],
             [[t, df, round(float(idf), 4)] for t, df, idf in e.vocabulary_table()])
        save("tfidf.csv", ["Term"] + ids,
             [[t] + [round(float(e.tfidf[t][d]), 4) for d in ids] for t in e.terms])
        save("vector_lengths.csv", ["Document ID", "Vector Length"],
             [[d, round(float(e.lengths[d]), 4)] for d in ids])
        save("normalized_tfidf.csv", ["Term"] + ids,
             [[t] + [round(float(e.norm[t][d]), 4) for d in ids] for t in e.terms])
       
        return out

    # -----------------------------------------------------
    # Display results
    # -----------------------------------------------------

    def _show_results(self, output_dir):
        e = self.eng
        ids = e.doc_ids
        self.output_dir = output_dir
        self._stop_progress()

        self.tables["index"].set_data(
            ("Term", "Document IDs and 1-based Positions"),
            [[t, "; ".join("%s: %s" % (d, ", ".join(map(str, p)))
                           for d, p in sorted(e.index[t].items(), key=lambda x: natural_key(x[0])))]
             for t in e.terms],
            [180, 900], left=(0, 1))

        self._fill_tf()

        self.tables["dfidf"].set_data(
            ("Term", "DF", "IDF = log10(N/DF)"),
            [[t, df, "%.4f" % idf] for t, df, idf in e.vocabulary_table()], [250, 150, 250])

        for key, data in (("tfidf", e.tfidf), ("norm", e.norm)):
            self.tables[key].set_data(
                ["Term"] + list(ids),
                [[t] + [fmt(data[t][d]) for d in ids] for t in e.terms],
                [150] + [90] * len(ids))

        self.tables["len"].set_data(
            ("Document", "Vector Length = sqrt(sum(tfidf^2))"),
            [[d, "%.4f" % e.lengths[d]] for d in ids], [180, 400])

        self.built = True
        self.cards["Unique terms"].set(str(len(e.terms)))
    
        self.badge.config(text="  %d docs  \u2022  %d terms  " % (e.N, len(e.terms)))
        self._refresh_nav()
        self.btn_build.config(state="normal")
        self.status.set("Completed  | Documents: %d | Terms: %d | CSV files saved in: %s"
                        % ( e.N, len(e.terms), output_dir))
        self.toast("Index built \u2022 CSV files exported")
        self.show_page("index")

    # -----------------------------------------------------
    # Queries
    # -----------------------------------------------------

    def _quick(self, query):
        self.q_var.set(query)
        self.run_query()

    def run_query(self):
        if not self.eng.index:
            messagebox.showinfo("Info", "Build the index first.")
            return
        query = self.q_var.get().strip()
        if not query:
            return
        try:
            r = self.eng.search(query, self.strip_punct.get())
        except Exception as exc:
            messagebox.showerror("Query Error", str(exc))
            return

        self.last_result, self.last_query = r, query
        if query in self.history:
            self.history.remove(query)
        self.history.insert(0, query)
        self.q_combo.config(values=self.history[:20])

        info = self.q_info
        info.delete("1.0", "end")
        info.insert("end", "Query: %s [%s query]\n" % (query, r["type"]))
        info.insert("end", "Query vector length = %.6f\n\n" % r["q_length"])
        info.insert("end", "%-12s %9s %9s %11s\n"
                    % ("Query term", "wTF", "TF-IDF", "Normalized"))
        for item in r["qvec"]:
            info.insert("end", "%-12s %9.4f %9.4f %11.4f\n"
                        % (item["term"], item["wtf"], item["tfidf"], item["norm"]))
        info.insert("end", "\nMatching documents: %s\n"
                    % (", ".join(sorted(r["matches"], key=natural_key)) or "none"))
        info.insert("end", "Ranking: %s\n" % (" > ".join(r["ranking"]) or "no matches"))

        length = r["phrase_len"]
        rows = []
        for rank, doc in enumerate(r["ranking"], 1):
            starts = r["matches"][doc]
            ranges = ", ".join("%d-%d" % (s, s + length - 1) for s in starts)
            rows.append([rank, doc, ", ".join(map(str, starts)) or "-", ranges or "-",
                         "%.4f" % r["similarity"][doc]])
        self.q_table.set_data(QUERY_COLS, rows, QUERY_WIDTHS, left=())
        self.chart.set_items([(d, r["similarity"][d]) for d in r["ranking"]])

        if rows:
            first = self.q_table.tree.get_children()[0]
            self.q_table.tree.selection_set(first)
        else:
            self.q_prev_title.config(text="Document preview  (no matching documents)")
            self._show_doc(self.q_preview, "")

        self.status.set("Query completed: %d matching documents." % len(r["ranking"]))

    def _result_selected(self, values):
        doc = str(values[1])
        starts = (self.last_result or {}).get("matches", {}).get(doc, [])
        length = (self.last_result or {}).get("phrase_len", 1)
        self.q_prev_title.config(text="Document preview  \u2014  %s  (%d match%s highlighted)"
                                 % (doc, len(starts), "" if len(starts) == 1 else "es"))
        self._show_doc(self.q_preview, doc, starts, length)

    # -----------------------------------------------------
    # Report / folders
    # -----------------------------------------------------

    def export_report(self):
        if not self.eng.index:
            messagebox.showinfo("Info", "Build the index first.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt",
                                            initialfile="IR_report_technology.txt",
                                            filetypes=[("Text files", "*.txt")])
        if path:
            try:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(self.eng.report_text(self.last_result, self.last_query))
                self.status.set("Report saved: %s" % path)
                self.toast("Report exported")
            except Exception as exc:
                messagebox.showerror("Export Error", str(exc))

    def open_output_folder(self):
        folder = self.output_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
        if not os.path.isdir(folder):
            messagebox.showinfo("Info", "Build the index first - the output folder does not exist yet.")
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except Exception as exc:
            messagebox.showerror("Error", str(exc))


if __name__ == "__main__":
    App().mainloop()
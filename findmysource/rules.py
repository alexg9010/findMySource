"""The rules fms uses to link outputs to scripts, in one place, each with its reason and examples.

cli.py applies them; tests/test_rules.py checks every example and that the README evidence table matches
EVIDENCE. Matching is static analysis of the scripts as text, so these are heuristics: the examples say what
each rule is meant to catch and what it must leave alone.
"""
from . import languages as L

# ---------- which files are scripts ----------
# one module per language in languages/: its extensions and the calls it knows
SCRIPT_EXT = L.extensions()
SCRIPT_NAMES = L.extensions(key="NAMES")  # matched as the end of the file name, like the extensions
NOTEBOOK_EXT = L.extensions(key="NOTEBOOKS")  # rendered by knitr/Quarto/Jupyter: stem-rule and chunk-folder
# skipped everywhere unless fms.json sets "exclude": editor, RStudio and cache files
EXCLUDE = ["rstudio-server-db", "rstudio_state", "__pycache__", "*_cache", "*.RData", ".Rhistory", "#*#", "%",
           ".DS_Store"]
SCRIPT_ONLY_EXCLUDE = ["build", "dist"]  # copies of scripts made by Python packaging; outputs may live there
# scripts that run other code from strings (Rscript -e "...", python -c "...", Snakemake shell: "..."): calls
# inside their string literals count. In all other scripts a string is text: 'saveRDS(x, "a.rds")' is no call.
CODE_IN_STRINGS = L.extensions(when=lambda x: getattr(x, "CODE_IN_STRINGS", False), names=True)

# ---------- read or write: from the name of the call that holds the path, in any language ----------
# regular expressions, matched anywhere in the last part of the call name (pd.DataFrame.to_csv -> to_csv)
WRITE_VERBS = ["save", "write", "dump", "export", "^to_", "store", "sink", "serial"]
READ_VERBS = ["read", "load", "open", "source", "import", "input", "scan", "include", "fetch"]
# R names verb.object (read.csv, write.fst, save.image): when the last part has no verb, a first part that is
# exactly one of these words decides. Exact words only, so Python objects such as reader.plot() stay mentions.
DOTTED_WRITE_WORDS = ["write", "save", "export", "dump"]
DOTTED_READ_WORDS = ["read", "load", "import"]
# an open()-style mode argument overrides the name: open(p, "w") writes although "open" reads.
# Perl: open($fh, '>', p), or two-argument open($fh, ">p") where the mode starts the name.
WRITE_MODES = ["w", "wb", "wt", "w+", "a", "ab", "a+", "x", ">", ">>", "+>", "+<"]
READ_MODES = ["r", "rb", "rt", "r+", "<"]
DIRECTION_EXAMPLES = [  # (call, direction): checked by tests/test_rules.py
    ('saveRDS(x, "out/x.rds")', "write"),
    ('df.to_csv("out/x.csv")', "write"),
    ('json.dump(d, open("out/x.json", "w"))', "write"),
    ('open("out/log.txt", mode="a")', "write"),
    ('readRDS("data/x.rds")', "read"),
    ('read.csv("data/x.csv")', "read"),  # R verb.object: the first part decides
    ('write.fst(df, "out/x.fst")', "write"),
    ('read.dcf("DESCRIPTION.dcf")', "read"),
    ('reader.plot("out/x.png")', "mention"),  # an object, not a verb: only exact words count
    ('write$plot("out/x.png")', "mention"),  # R list member, not verb.object: only the dot form counts
    ('read$plot("out/x.png")', "mention"),
    ('np.load("data/x.npy")', "read"),
    ('open("data/x.txt")', "read"),
    ("open(my $out, '>', \"out/x.gff\")", "write"),  # Perl three-argument open: the mode decides
    ("open(my $log, '>>', \"out/x.log\")", "write"),
    ("open(my $in, '<', \"data/x.gtf\")", "read"),
    ('open(OUT, ">out/x.txt")', "write"),  # Perl two-argument open: the mode is the start of the name
    ('open(IN, "<data/x.txt")', "read"),
    ('plot_volcano("out/x.pdf")', "mention"),  # unknown verb: only a mention
    ("lapply(files, readRDS)", "read"),  # apply-style call: the function it applies decides
    ("purrr::map(files, arrow::read_parquet)", "read"),
    ("map(pd.read_csv, files)", "read"),
    ("lapply(files, print)", "mention"),
    ("lapply(read_files, print)", "mention"),  # only the function's position decides, not a data name
    ("sapply(X = files, FUN = readRDS)", "read"),
    ("lapply(X = files, readRDS)", "read"),  # a named data argument frees its position
    ("lapply(files, read_data, x = TRUE)", "read"),  # x= is passed on to read_data, it is no data formal
    ("mapply(read_data, x = files)", "read"),  # the function comes first: nothing before it to free
    ("lapply(files, FUN = show, readRDS)", "mention"),  # a named FUN wins; readRDS goes to show() through ...
]
# languages whose ordinary strings may span lines ("first\nline."): MULTILINE_STRINGS in languages/
MULTILINE_STRINGS = L.extensions(when=lambda x: getattr(x, "MULTILINE_STRINGS", False))
STRING_EXAMPLES = [  # same format as the evidence examples: a call inside a string is text, except in shell scripts
    {"why": "a call written inside a string is text in R and Python",
     "files": {"a.R": "example <- 'saveRDS(x, \"out/a.rds\")'\n", "b.py": "doc = 'df.to_csv(\"out/b.csv\")'\n",
               "out/a.rds": "", "out/b.csv": ""},
     "links": {"out/a.rds": "", "out/b.csv": ""}},
    {"why": "in MATLAB ' is also the transpose operator, so it cannot start a string to blank",
     "files": {"m.m": "y = x'; save('out/m.csv', 'y', '-ascii');\n", "out/m.csv": ""},
     "links": {"out/m.csv": "m.m write"}},
    {"why": "an f-string's {...} fields are code; its text is not",
     "files": {"f.py": "print(f\"{df.to_csv('out/f.csv')}\")\nnote = f\"df.to_csv('out/g.csv') for {name}\"\n",
               "out/f.csv": "", "out/g.csv": ""},
     "links": {"out/f.csv": "f.py write", "out/g.csv": ""}},
    {"why": "a field with a nested format spec is code too",
     "files": {"n.py": "width = 10\nprint(f\"{df.to_csv('out/n.csv'):{width}}\")\n", "out/n.csv": ""},
     "links": {"out/n.csv": "n.py write"}},
    {"why": "strings inside an f-string field are text: their braces and calls do not count",
     "files": {"fms.json": '{"write_functions": {"convert_all": 0}}',
               "p.py": "print(f\"{df.to_csv('out/p.csv') if '{' else 0}\")\npath = \"plots\"\nprint(f\"{'convert_all(path)'}\")\n",
               "out/p.csv": "", "plots/c.png": ""},
     "links": {"out/p.csv": "p.py write", "plots/c.png": ""}},
    {"why": "quotes in an f-string's text do not pair with quotes inside its fields",
     "files": {"s.py": "print(f\"Saved '{df.to_csv('out/s.csv')}'\")\n", "out/s.csv": ""},
     "links": {"out/s.csv": "s.py write"}},
    {"why": "Julia runs $(...) inside strings",
     "files": {"j.jl": "out = \"out/j.csv\"\nprintln(\"$(write(out, data))\")\n", "out/j.csv": ""},
     "links": {"out/j.csv": "j.jl write"}},
    {"why": "a triple-quoted string spanning lines is text too",
     "files": {"t.py": "doc = \"\"\"Example:\nsaveRDS(x, 'out/t.rds')\n\"\"\"\n", "out/t.rds": ""},
     "links": {"out/t.rds": ""}},
    {"why": "a configured write function is a call like any other: quoted, it is text",
     "files": {"fms.json": '{"write_functions": {"convert_all": 0}}',
               "w.R": "example <- 'convert_all(\"figs\")'\nconvert_all(\"plots\")\n", "figs/a.png": "", "plots/b.png": ""},
     "links": {"figs/a.png": "", "plots/b.png": "w.R write-glob"}},
    {"why": "an R string can span lines: its closing quote does not open a new string",
     "files": {"a.R": "note <- \"first\nline.\"; saveRDS(x, \"out/a.rds\")\n", "out/a.rds": ""},
     "links": {"out/a.rds": "a.R write"}},
    {"why": "a line inside an R string that starts with # is not a comment",
     "files": {"a.R": "x <- \"start\n# end\"; pdf(\"out/a.pdf\")\n", "out/a.pdf": ""},
     "links": {"out/a.pdf": "a.R lang-write"}},
    {"why": "an R string can continue on the next line after a backslash",
     "files": {"a.R": "note <- \"first\\\nline.\"\nsaveRDS(x, \"out/a.rds\")\n", "out/a.rds": ""},
     "links": {"out/a.rds": "a.R write"}},
    {"why": "a call in an R string that spans lines is text too",
     "files": {"b.R": "msg <- 'first\nsaveRDS(x, \"out/b.rds\")'\n", "out/b.rds": ""},
     "links": {"out/b.rds": ""}},
    {"why": "a shell script runs code from strings",
     "files": {"run.sh": "python -c \"df.to_csv('out/c.csv')\"\n", "out/c.csv": ""},
     "links": {"out/c.csv": "run.sh write"}},
]

# shell command lines (shell scripts, Snakemake shell:, Makefile recipes): languages/shell.py
SHELL_SCRIPTS = L.extensions(when=lambda x: getattr(x, "SYNTAX", "") in ("shell", "snakemake"), names=True)
SHELL_WRITE_FLAGS, SHELL_WRITE_COMMANDS = L.shell.WRITE_FLAGS, L.shell.WRITE_COMMANDS
# Snakemake rules: languages/snakemake.py
SNAKEMAKE_SCRIPTS = L.extensions(when=lambda x: getattr(x, "SYNTAX", "") == "snakemake", names=True)
SNAKEMAKE_WRITE, SNAKEMAKE_READ, SNAKEMAKE_WRAPPERS = L.snakemake.WRITE, L.snakemake.READ, L.snakemake.WRAPPERS

# ---------- path builders, recognised by the shape of their name in any language ----------
# the calls of each role come from languages/ ("join", "concat", "wrap", "format")
JOIN_CALLS, CONCAT_CALLS, WRAP_CALLS, FORMAT_CALLS = (list(L.calls(r)) for r in ("join", "concat", "wrap", "format"))
BUILDER_EXAMPLES = [  # (expression, variables, path pattern): "*" is a part only known at run time
    ('file.path(out, "pca.png")', {"out": "figures"}, "figures/pca.png"),
    ('os.path.join(OUT, f"hist_{feature}.svg")', {"OUT": "figures"}, "figures/hist_*.svg"),
    ('Path(OUT) / "model.pkl"', {"OUT": "results"}, "results/model.pkl"),
    ('paste0(out, "/plot_", g, ".png")', {"out": "figures"}, "figures/plot_*.png"),
    ('sprintf("%s/table_%d.csv", out, i)', {"out": "results"}, "results/table_*.csv"),
    ('"{}/x.csv".format(out)', {"out": "results"}, "results/x.csv"),
    ('list.files(out, pattern = "\\\\.tsv$", full.names = TRUE)', {"out": "results"}, "results/*.tsv"),
    ('list.files("results", pattern = "^de_.*\\\\.csv$")', {}, "results/de_*.csv"),
    ('list.files("results", pattern = ".csv")', {}, "results/*.csv"),  # unanchored: taken as the end of the name
    ('list.files(wdir, pattern = "mbias_.{3}\\\\.txt")', {"wdir": "qc"}, "qc/*mbias_*.txt"),  # unanchored start too
    ('list.files("results", pattern = "[0-9]+\\\\.csv")', {}, "results/*"),  # a regex beyond .* and \\.: any file
    ('Sys.glob(file.path(out, "*.png"))', {"out": "figures"}, "figures/*.png"),
    ('glob.glob(os.path.join(OUT, "*.csv"))', {"OUT": "results"}, "results/*.csv"),
]
# directory listings stand for the files they list: list.files(dir, pattern = regex) and fs::dir_ls(dir, glob =,
# regexp =) -> dir/<glob>; Sys.glob(), glob.glob() -> their pattern. A regex becomes a glob when it uses only
# ^, $, .*, .+, .{n} and \\.; an unanchored one is taken as the end of the name; any other regex lists every file (*).
LIST_CALLS, GLOB_CALLS = list(L.calls("list")), list(L.calls("glob"))
# apply-style calls: lapply(files, readRDS) reads, because the function they apply reads. The function is the
# argument at these positions (map: purrr's map(.x, .f) or Python's map(f, xs)) or named in APPLY_FUNCTION_ARGS.
APPLY_CALLS = L.calls("apply")
APPLY_FUNCTION_ARGS = ["FUN", "fun", ".f", "f", "func"]
APPLY_DATA_ARGS = ["X", ".x", ".l", "cl"]  # named, these free their position: lapply(X = files, readRDS)
# format calls are case-sensitive (GLUE() is not glue()); the other builders are not
# a string is a candidate file path when it ends in an extension of up to 8 characters
FILE_EXT_RE = r"\.[A-Za-z][A-Za-z0-9]{0,7}$"

# ---------- R fallback: known R functions that do not say "write" or "read" in their name ----------
# call name -> index of the positional file argument (a named file=/filename=/path=/con= argument wins)
R_WRITE = {n: (p[0] if p else None) for n, p in L.calls("write").items()}  # None: file= only
R_READ = {n: p[0] for n, p in L.calls("read").items()}
R_FILE_ARGS = L.r.FILE_ARGS

# ---------- linking: evidence that a script made a file, strongest first ----------
# Only the strongest kind found for an output is reported; ties keep every script with that kind.
# "files": a tiny project; "links": output -> "script label" expected in the manifest ("" = no source).
# The order follows measured precision (tests/precision.py, #39): in 124 hand-checked outputs of two real projects
# write, stem-rule, lang-write and chunk-folder were always right, write-glob in 10 of 14, the rest less often.
EVIDENCE = [
    {"label": "write", "strength": "strong", "meaning": "writes to exactly this path",
     "example": {"files": {"a.R": 'saveRDS(x, "out/x.rds")\n', "out/x.rds": ""},
                 "links": {"out/x.rds": "a.R write"}}},
    {"label": "stem-rule", "strength": "strong",
     "meaning": "rendered report (`analysis.html`) next to its `analysis.Rmd` / `.qmd` / `.ipynb`",
     "example": {"files": {"analysis.Rmd": "```{r}\nx <- 1\n```\n", "analysis.html": "", "other.html": ""},
                 "links": {"analysis.html": "analysis.Rmd stem-rule", "other.html": ""}}},
    {"label": "name", "strength": "strong",
     "meaning": 'passes this file name to a writing function, e.g. `save_table(df, "de_table")`',
     "example": {"files": {"a.R": 'save_table(df, "de_table")\n', "out/de_table.tsv": "", "out/de.tsv": ""},
                 "links": {"out/de_table.tsv": "a.R name", "out/de.tsv": ""}}},
    {"label": "lang-write", "strength": "medium",
     "meaning": "language-specific fallback, currently R: a known write function without a write verb in its "
                "name, such as `pdf()` and `png()`",
     "example": {"files": {"a.R": 'pdf("figs/volcano.pdf")\n', "figs/volcano.pdf": ""},
                 "links": {"figs/volcano.pdf": "a.R lang-write"}}},
    {"label": "chunk-folder", "strength": "medium",
     "meaning": "in `analysis_files/` next to `analysis.Rmd` / `.qmd` / `.ipynb`, where knitr and Quarto put chunk "
                "figures",
     "example": {"files": {"analysis.Rmd": "```{r}\nplot(1)\n```\n", "analysis_files/figure-html/p-1.png": "",
                           "other_files/p-1.png": ""},
                 "links": {"analysis_files/figure-html/p-1.png": "analysis.Rmd chunk-folder",
                           "other_files/p-1.png": ""}}},
    {"label": "write-glob", "strength": "medium", "meaning": "writes to a path that matches only through wildcards",
     "example": {"files": {"a.py": 'for g in genes:\n    plt.savefig(f"figs/{g}.png")\n', "figs/GATA4.png": "",
                           "figs/notes.txt": ""},
                 "links": {"figs/GATA4.png": "a.py write-glob", "figs/notes.txt": ""}}},
    {"label": "lang-glob", "strength": "medium",
     "meaning": "R fallback: a known write function such as `png()`, matched through wildcards",
     "example": {"files": {"a.R": 'for (g in genes) png(paste0("figs/", g, ".png"))\n', "figs/MYH6.png": ""},
                 "links": {"figs/MYH6.png": "a.R lang-glob"}}},
    {"label": "mention", "strength": "weak",
     "meaning": "the path appears in the script, but no read or write was recognised",
     "example": {"files": {"a.R": 'plot_volcano(res, "figs/volcano.pdf")\n', "figs/volcano.pdf": ""},
                 "links": {"figs/volcano.pdf": "a.R mention"}}},
    {"label": "mention-glob", "strength": "weak",
     "meaning": "the path appears with wildcards, but no read or write was recognised. "
                "It needs a literal part besides its extensions: `*/*.txt.gz` could be any such file",
     "example": {"files": {"a.R": 'for (g in genes) plot_gene(g, paste0("figs/", g, ".pdf"))\n'
                                  'unlink(file.path(d, paste0(s, ".txt.gz")))\n',
                           "figs/GATA4.pdf": "", "data/raw/sample1.txt.gz": ""},
                 "links": {"figs/GATA4.pdf": "a.R mention-glob", "data/raw/sample1.txt.gz": ""}}},
]
RANK = {e["label"]: i for i, e in enumerate(EVIDENCE)}

# ---------- deciding between scripts ----------
# A script that reads a file is not its source just because it also names it: its weaker evidence is dropped.
DROPPED_FOR_READERS = ("mention", "name", "chunk-folder")
ARBITRATION_EXAMPLES = [  # same format as the evidence examples
    {"why": "a file in an Rmd's _files folder: the knitted Rmd beats a wildcard write elsewhere (measured in #39: "
            "chunk-folder was right in 20 of 20 checked outputs, write-glob in 10 of 14)",
     "files": {"analysis.Rmd": "```{r p}\nplot(1)\n```\n",
               "plots.R": 'ggsave(file.path(out, "figure-html", paste0(name, ".png")))\n',
               "analysis_files/figure-html/p-1.png": ""},
     "links": {"analysis_files/figure-html/p-1.png": "analysis.Rmd chunk-folder"}},
    {"why": "explicit evidence from another script beats a guess from the folder name",
     "files": {"analysis.Rmd": "```{r}\nx <- 1\n```\n", "plot.R": 'ggsave("analysis_files/p.png")\n',
               "analysis_files/p.png": ""},
     "links": {"analysis_files/p.png": "plot.R write"}},
    {"why": "a script that reads a file is not its source",
     "files": {"make.R": 'saveRDS(x, "out/x.rds")\n', "use.R": 'x <- readRDS("out/x.rds")\nmessage("out/x.rds")\n',
               "out/x.rds": ""},
     "links": {"out/x.rds": "make.R write"}},
]

# ---------- dates ----------
# an output is "possibly stale" when its script was edited more than this after it was written
# (edits within the hour are usually "ran it, then fixed a comment"). The report gets it from the scan data.
STALE_SECONDS = 3600

# ---------- the project's own functions ----------
# a call of a function defined in the script or a sourced one is followed into its body with the call's arguments,
# also calls inside that body, up to this many calls deep (examples in languages/r.py)
CALL_DEPTH = 3

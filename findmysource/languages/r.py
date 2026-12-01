"""R, R Markdown and Quarto."""
EXTENSIONS = (".r", ".rmd", ".qmd")
NOTEBOOKS = (".rmd", ".qmd")  # rendered by knitr/Quarto
MULTILINE_STRINGS = True  # "first\nline." is one string (not in Python, Julia or MATLAB)
# argument names that hold the file, whatever their position (the R fallback, parse_script)
FILE_ARGS = ("file", "filename", "path", "con")
CALLS = {
    # path builders
    **{n: "join" for n in "file.path path path_join".split()},
    **{n: "concat" for n in "paste0 str_c stri_c stri_paste".split()},
    **{n: "wrap" for n in "as.character normalizePath path.expand I toString".split()},
    **{n: "format" for n in "paste sprintf glue str_glue".split()},
    # directory listings: list.files(dir, pattern = regex), fs::dir_ls(dir, glob =, regexp =), Sys.glob(pattern)
    "list.files": "list", "dir_ls": "list", "Sys.glob": "glob",
    # apply-style calls: the function at this position decides (purrr's map(.x, .f))
    **{n: "apply 1" for n in "lapply sapply vapply map_df map_dfr map_dfc walk imap pmap future_map "
                             "future_lapply mclapply map".split()},
    "mapply": "apply 0", "Map": "apply 0", "parLapply": "apply 2",
    # known functions that do not say "write" or "read" in their name, with the position of the file
    **{n: "write 1" for n in "saveRDS write_rds write_csv write.csv write.csv2 write.table write_tsv write_delim "
                             "fwrite writeLines write.xlsx saveWidget write_xlsx write_parquet".split()},
    **{n: "write 0" for n in "ggsave pdf png jpeg tiff svg bmp sink save.image".split()},
    "save": "write",  # save(): file= only
    **{n: "read 0" for n in "readRDS read_rds read_csv read.csv read.csv2 read.table read_tsv read_delim read.delim "
                            "read_excel fread load readLines read_xlsx read_parquet import source".split()},
}
EXAMPLES = [  # same format as the evidence examples
    {"why": "a YAML param is its default or any value: another script may render the Rmd with other params",
     "files": {"report.Rmd": "---\nparams:\n  out: results/default\n---\n```{r}\n"
                             "write.csv(x, file.path(params$out, \"table.csv\"))\n```\n",
               "run.R": 'rmarkdown::render("report.Rmd", params = list(out = "results/batch2"))\n',
               "results/default/table.csv": "", "results/batch2/table.csv": ""},
     "links": {"results/default/table.csv": "report.Rmd write", "results/batch2/table.csv": "report.Rmd write-glob"}},
    {"why": "a render may change one param and keep the others",
     "files": {"report.Rmd": "---\nparams:\n  out: results/default\n  name: table.csv\n---\n```{r}\n"
                             "write.csv(x, file.path(params$out, params$name))\n```\n",
               "results/batch2/table.csv": ""},
     "links": {"results/batch2/table.csv": "report.Rmd write-glob"}},
    {"why": "a read with a param as * is no evidence: it does not make the Rmd a reader of every match",
     "files": {"report.Rmd": "---\nparams:\n  id: seed\n---\n```{r}\n"
                             "x <- read.csv(file.path(\"results\", paste0(params$id, \".csv\")))\n"
                             "plot_final(x, \"results/final.csv\")\n```\n",
               "results/seed.csv": "", "results/final.csv": ""},
     "links": {"results/seed.csv": "", "results/final.csv": "report.Rmd mention"}},
    {"why": "only a document's own YAML params vary, not a params$ value set by a sourced script",
     # write_report(): not an R fallback call (the fallback does not inherit variables from sourced scripts)
     "files": {"config.R": 'params$out <- "results/fixed"\n',
               "report.R": 'source("config.R")\nwrite_report(x, file.path(params$out, "table.csv"))\n',
               "results/fixed/table.csv": "", "results/other/table.csv": ""},
     "links": {"results/fixed/table.csv": "report.R write", "results/other/table.csv": ""}},
    {"why": "a function from a sourced script writes where its caller says: the caller made the files",
     "files": {"helpers.R": 'run_overlap <- function(panel, prefix, out_dir = "results/overlap") {\n'
                            '  pdf(file.path(out_dir, paste0(prefix, "_plots.pdf")))\n  dev.off()\n'
                            '  saveRDS(panel, file.path(out_dir, paste0(prefix, ".RDS")))\n}\n',
               "analysis.R": 'source("helpers.R")\nrun_overlap(a, "batch1")\nrun_overlap(b, prefix = "batch2")\n',
               "results/overlap/batch1_plots.pdf": "", "results/overlap/batch1.RDS": "",
               "results/overlap/batch2_plots.pdf": ""},
     "links": {"results/overlap/batch1_plots.pdf": "analysis.R lang-write", "results/overlap/batch1.RDS": "analysis.R write",
               "results/overlap/batch2_plots.pdf": "analysis.R lang-write"}},
    {"why": "... also when that function writes through another function of the helper",
     "files": {"helpers.R": 'run_all <- function(x, out_dir, prefix) {\n  emit(x, file.path(out_dir, paste0(prefix, ".RDS")))\n}\n'
                            'emit <- function(obj, path) {\n  saveRDS(obj, path)\n}\n',
               "analysis.R": 'source("helpers.R")\nrun_all(a, "results", "batch1")\n',
               "results/batch1.RDS": ""},
     "links": {"results/batch1.RDS": "analysis.R write"}},
    {"why": "a sourced function is followed also when its { is on the next line, it writes with write.fst(), "
            "is called without arguments, or a default uses a later parameter",
     "files": {"helpers.R": 'keep <- function(x, path)\n{\n  emit(x, path)\n}\n'
                            'emit <- function(x, p) write.fst(x, p)\n'
                            'defaults <- function(path = "results/d.rds") saveRDS(1, path)\n'
                            'later <- function(path = file.path(dir, "l.rds"), dir = "old") saveRDS(1, path)\n',
               "analysis.R": 'source("helpers.R")\ndir <- "elsewhere"\nkeep(a, "results/k.fst")\ndefaults()\n'
                             'later(dir = "results")\n',
               "results/k.fst": "", "results/d.rds": "", "results/l.rds": ""},
     "links": {"results/k.fst": "analysis.R write", "results/d.rds": "analysis.R write",
               "results/l.rds": "analysis.R write"}},
]

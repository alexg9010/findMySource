"""fms <file> / <folder> / <script> on a copy of examples/r-project.  python tests/test_cli.py  or  pytest"""
import os, shutil, subprocess, sys, tempfile, urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "examples"))
import set_dates


def fms(cwd, *args, input=None):
    p = subprocess.run([sys.executable, "-m", "findmysource", *args], cwd=cwd, capture_output=True, text=True,
                       input=input, env={**os.environ, "PYTHONPATH": REPO})
    return p.returncode, p.stdout


def test_cli():
    d = os.path.join(tempfile.mkdtemp(), "rp")
    shutil.copytree(os.path.join(REPO, "examples", "r-project"), d)
    set_dates.main(d)
    code, out = fms(d)
    assert code == 0 and "9 of 12 outputs traced" in out, out
    code, out = fms(d, "figures/qc/pca.png")
    assert code == 0 and "<- scripts/03_figures.R" in out and 'ggsave(file.path(fig_dir, "pca.png"))' in out, out
    assert "data/raw/counts.csv  (raw input)" in out, out          # upstream chain reaches the raw data
    code, out = fms(os.path.join(d, "figures"), "qc/pca.png")      # relative to a subfolder
    assert "<- scripts/03_figures.R" in out, out
    code, out = fms(d, ".")
    assert code == 1 and "figures/qc/pca.png" in out, out          # stale -> exit 1
    code, out = fms(d, "results")
    assert code == 0 and "nothing possibly stale" in out, out
    assert "results/model.rds  <- scripts/02_model.Rmd" in out, out   # then every output under it
    code, out = fms(d, "figures")
    assert code == 1 and "figures/qc/pca.png  <- scripts/03_figures.R ⚠" in out, out
    code, out = fms(d, "scripts/02_model.Rmd")
    assert "results/model.rds" in out and "results/clean.rds" in out, out


def test_complete():
    sys.path.insert(0, REPO)
    from findmysource.cli import complete
    c = {"figures/qc/pca.png", "figures/umap.pdf", "scripts/a.R"}
    assert complete(c, "fig") == ["figures/"]
    assert complete(c, "figures/") == ["figures/qc/", "figures/umap.pdf"]
    assert complete(c, "figures/qc/") == ["figures/qc/pca.png"]
    assert complete(c, "x") == []


def test_pick():
    sys.path.insert(0, REPO)
    from findmysource.cli import pick
    items = [".", "figures/", "figures/qc/pca.png", "figures/umap.pdf", "scripts/a.R"]
    run = lambda keys: pick(items, lambda p: f"about {p}\n" + "x" * 200, iter(keys).__next__, screen.append, 80, 10)
    screen = []
    assert run(["fig", "\x1b[B", "\r"]) == "figures/qc/pca.png"       # filter, down, Enter
    assert "about figures/qc/pca.png" in screen[-1] and "3/5" in screen[-1]
    assert run(["fig", "u", "\x7f", "\x7f", " pdf", "\r"]) == "figures/umap.pdf"  # backspace, two words
    assert run(["zzz", "\r"]) is None and run(["\x1b"]) is None        # no match, Esc
    assert run(["\x0e", "\x0e", "\x10", "\r"]) == "figures/"           # Ctrl-N, Ctrl-N, Ctrl-P
    assert run(["fig\x1b[B\r"]) == "figures/qc/pca.png"                # one read with several keys
    assert run(["fig", "\x1b[", "B", "\r"]) == "figures/qc/pca.png"    # an arrow key split over two reads
    assert run(["\x1b[", ""]) is None                                   # EOF inside an escape sequence: quit


def test_interactive():
    d = os.path.join(tempfile.mkdtemp(), "rp")
    shutil.copytree(os.path.join(REPO, "examples", "r-project"), d)
    set_dates.main(d)
    code, out = fms(d, "-i", input="figures/qc/pca.png\nnope.txt\n")  # ends at EOF
    assert code == 0 and "possibly stale outputs under ./" in out, out  # starts with what is stale here
    assert "<- scripts/03_figures.R" in out and "nope.txt: no such file or folder" in out, out
    code, out = fms(d, "-i", input="q\nfigures/qc/pca.png\n")
    assert code == 0 and "upstream:" not in out, out                     # q quits
    code, out = fms(os.path.join(d, "figures"), "-i", input="qc/pca.png\nqc/pca.png\n")  # from a subfolder
    assert out.count("<- scripts/03_figures.R  (write") == 2, out         # the project root stays the same


def test_candidates_include_scripts_that_only_read():
    sys.path.insert(0, REPO)
    from findmysource.cli import candidates
    d = os.path.realpath(tempfile.mkdtemp())  # cache.json holds real paths (/var -> /private/var on macOS)
    os.makedirs(os.path.join(d, "out"))
    open(os.path.join(d, "make.R"), "w").write('saveRDS(x, "out/x.rds")\n')
    open(os.path.join(d, "use.R"), "w").write('x <- readRDS("out/x.rds")\n')
    open(os.path.join(d, "out", "x.rds"), "w").close()
    fms(d)
    assert {"make.R", "use.R", "out/", "out/x.rds"} <= set(candidates(os.path.join(d, ".fms"), d, d)), candidates(os.path.join(d, ".fms"), d, d)


def test_rerun_uses_the_cache():
    d = os.path.join(tempfile.mkdtemp(), "rp")
    shutil.copytree(os.path.join(REPO, "examples", "r-project"), d)
    run = lambda: subprocess.run([sys.executable, "-m", "findmysource"], cwd=d, capture_output=True, text=True,
                                 env={**os.environ, "PYTHONPATH": REPO}).stderr
    assert "(4 read, 0 from cache)" in run()
    assert "no changes since the last scan" in run()             # nothing changed: report kept
    with open(os.path.join(d, "scripts", "01_load.R"), "a") as fh: fh.write("\n# edit\n")
    err = run()
    assert "(1 read, 3 from cache)" in err and "outputs matched" in err, err  # only the edited script is re-read


def test_a_changed_language_module_clears_the_cache():
    d = os.path.join(tempfile.mkdtemp(), "rp")
    shutil.copytree(os.path.join(REPO, "examples", "r-project"), d)
    run = lambda: subprocess.run([sys.executable, "-m", "findmysource"], cwd=d, capture_output=True, text=True,
                                 env={**os.environ, "PYTHONPATH": REPO}).stderr
    run()
    mod = os.path.join(REPO, "findmysource", "languages", "r.py")
    st = os.stat(mod)
    try:
        os.utime(mod, (st.st_atime, st.st_mtime + 10))  # as if a call was added to the R module
        assert "(4 read, 0 from cache)" in run()
    finally: os.utime(mod, (st.st_atime, st.st_mtime))



def test_serve_from_a_subfolder():
    d = os.path.join(tempfile.mkdtemp(), "rp")
    shutil.copytree(os.path.join(REPO, "examples", "r-project"), d)
    fms(d)
    p = subprocess.Popen([sys.executable, "-m", "findmysource", "--serve", "0"], cwd=os.path.join(d, "figures"),
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": REPO})
    try:
        line = next(l for l in p.stderr if l.startswith("serving"))
        assert os.path.join(os.path.realpath(d), ".fms") in line, line                  # the project's report, not figures/
        page = urllib.request.urlopen(line.split(" at ")[1].split()[0], timeout=10).read().decode()
        assert "<title>" in page, page[:200]
    finally:
        p.kill()


if __name__ == "__main__":
    test_cli()
    test_rerun_uses_the_cache()
    test_a_changed_language_module_clears_the_cache()
    test_serve_from_a_subfolder()
    print("ok")

"""tests/precision.py on an example project, labelled from its expected.json.  python tests/test_precision.py  or  pytest"""
import json, os, shutil, subprocess, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tests"))
import precision


def test_precision_on_an_example():
    d = os.path.join(tempfile.mkdtemp(), "mp")
    shutil.copytree(os.path.join(REPO, "examples", "multi-project"), d)
    subprocess.run([sys.executable, "-m", "findmysource"], cwd=d, check=True, capture_output=True,
                   env={**os.environ, "PYTHONPATH": REPO})
    rows = precision.manifest(os.path.join(d, ".fms", "manifest.tsv"))
    truth = json.load(open(os.path.join(d, "expected.json")))["outputs"]
    labels = precision.sample(rows, 100, 1)
    assert len(labels) == len(rows) and len({precision.kind(r) for r in labels}) > 3
    for lab in labels: lab["correct"] = "y" if set(lab["sources"].split(";")) & set(truth[lab["output"]]) else "n"
    res, again = precision.score(rows, labels)
    assert all(c["n"] == 0 and c["y"] for c in res.values()) and not again, res
    labels[0]["sources"] = "other.R"  # labelled when another script was chosen: check it again, do not score it
    res, again = precision.score(rows, labels)
    assert again == [labels[0]["output"]]


if __name__ == "__main__":
    test_precision_on_an_example()
    print("ok")

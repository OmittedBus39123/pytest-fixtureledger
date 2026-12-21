import json
import subprocess
import sys
from pathlib import Path

import pytest


def run(folder, *options, status=0):
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", *options],
                            cwd=folder, text=True, capture_output=True, timeout=40)
    log = result.stdout + result.stderr
    assert result.returncode == status, log
    return log


@pytest.fixture
def suite(tmp_path):
    source = Path(__file__).resolve().parents[1] / "examples/test_shop.py"
    (tmp_path / "test_shop.py").write_bytes(source.read_bytes())
    return tmp_path


def test_opt_in(suite):
    assert "FixtureLedger" not in run(suite)


@pytest.mark.parametrize("workers", [1, 2])
def test_counts(suite, workers):
    options = []
    if workers == 2:
        pytest.importorskip("xdist")
        options = ["-n", "2"]
    log = run(suite, "--ledger-json", "data/report.json", *options)
    assert "FixtureLedger" in log
    rows = json.loads((suite / "data/report.json").read_text())["fixtures"]
    stats = {r["id"]: r for r in rows}
    assert stats["test_shop.py::cart[cart]"]["calls"] == 8
    assert stats["test_shop.py::catalog[catalog]"]["calls"] == workers
    assert all(r["seconds"] >= r["peak"] >= 0 for r in rows)


def test_regression(suite):
    run(suite, "--ledger-json", "base.json")
    run(suite, "--ledger-check", "base.json")
    script = suite / "test_shop.py"
    script.write_text(script.read_text().replace('scope="session"', 'scope="function"'))
    assert "1 -> 8 setups" in run(suite, "--ledger-check", "base.json", status=1)


def test_invalid(suite):
    (suite / "bad.json").write_text("{}")
    assert "Cannot read" in run(suite, "--ledger-check", "bad.json", status=4)


def test_failed_fixture(suite):
    (suite / "test_shop.py").write_text(
        "import pytest\n@pytest.fixture\ndef broken(): raise ValueError()\n"
        "def test_example(broken): pass\n")
    assert "broken[broken]" in run(suite, "--fixture-ledger", status=1)

def test_report(suite):
    from fixtureledger import load, render
    run(suite, "--ledger-json", "report.json")
    rows = load(suite / "report.json")
    before = {k: dict(v, calls=1) for k, v in rows.items()}
    rows["<script>"] = next(iter(rows.values()))
    html, md = render([("base", before), ("<today>", rows)])
    assert "+7" in html and "+7" in md
    assert "<script>" not in html and "&lt;today&gt;" in html
    assert "immutable" in html


def test_empty_report():
    from fixtureledger import render
    assert "0.00 ms" in render([("empty", {})])[0]

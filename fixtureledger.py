"""Generate offline HTML and Markdown summaries from FixtureLedger JSON."""
import argparse
from html import escape
import json
import math
from pathlib import Path


def load(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["version"] != 1:
        raise ValueError("Unsupported schema")
    rows = {}
    for row in data["fixtures"]:
        key = row["id"]
        if not isinstance(key, str) or key in rows or not isinstance(row["scope"], str):
            raise ValueError("Invalid fixture identifier or scope")
        if type(row["calls"]) is not int or row["calls"] < 1:
            raise ValueError("Invalid call count")
        for field in ("seconds", "peak"):
            if not math.isfinite(row[field]) or row[field] < 0:
                raise ValueError("Invalid duration")
        rows[key] = row
    return rows


def advice(row):
    if row["seconds"] < .01:
        return "Low total cost. Keep isolation."
    if row["calls"] > 1 and row["peak"] < row["seconds"] * .6:
        if row["scope"] == "function":
            return "Check for repeated immutable work. Keep mutable state per test."
        return "Check parameter groups and worker counts before changing scope."
    return "Profile the peak setup for I/O or startup costs."


def render(runs):
    latest = runs[-1][1]
    base = runs[0][1] if len(runs) > 1 else {}
    totals = [sum(r["seconds"] for r in rows.values()) for _, rows in runs]
    top = max(totals) or 1
    history = "".join(
        f"<div>{escape(name)} <b>{t*1000:.2f} ms</b>"
        f'<meter min="0" max="{top}" value="{t}"></meter></div>'
        for (name, _), t in zip(runs, totals)
    )
    label = "Latest run" if len(runs) == 1 else "Latest vs first run"
    md = ["## FixtureLedger • " + label, "",
          f"Summed setup time: {totals[-1]*1000:.2f} ms", "",
          "| Fixture | Calls | Change | Total ms | Review |",
          "|---|---:|---:|---:|---|"]
    body = []
    for key, row in sorted(latest.items(), key=lambda p: -p[1]["seconds"]):
        n = row["calls"]
        delta = "new" if len(runs) > 1 else "—"
        if key in base:
            delta = f"{n - base[key]['calls']:+d}"
        hint = advice(row)
        ms = row["seconds"] * 1000
        body.append(f'<tr><td>{escape(key)}<small>{escape(row["scope"])}</small></td>'
                    f'<td>{n}</td><td>{delta}</td><td>{ms:.2f}</td>'
                    f'<td>{row["peak"]*1000:.2f}</td><td>{hint}</td></tr>')
        safe = escape(" ".join(key.split())).replace("|", "&#124;").replace(chr(96), "&#96;")
        if len(body) <= 15:
            md.append(f"| {chr(96)}{safe}{chr(96)} | {n} | {delta} | {ms:.2f} | {hint} |")
    removed = len(base.keys() - latest.keys())
    note = f"{removed} baseline fixtures absent. Compare runs with identical selection and workers."
    md.extend(["", "Top 15 by total setup time. " + note, ""])
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FixtureLedger • Setup report</title>
<style>
body{font:16px/1.5 system-ui;background:#f4f7f8;color:#163349;max-width:1120px;margin:4vw auto;padding:1rem}
header{color:#9cf1d6;background:#112f40;padding:1.6rem;border-radius:16px}
h1{color:white;font-size:2.5rem;margin:.4rem 0}section{background:white;border-radius:14px;padding:1.2rem;overflow:auto;margin-top:1rem}
h2{margin:0 0 .7rem}meter{display:block;width:100%;height:16px;margin-bottom:10px}b{float:right}
table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:12px;border-bottom:1px solid #dde7ea}
th,small{color:#086758}small{display:block}td:first-child{overflow-wrap:anywhere;min-width:180px;font-family:monospace}
tr:hover{background:#ebfaf5}td:last-child{min-width:190px}
</style><header>FIXTURELEDGER &nbsp; / &nbsp; SETUP REPORT"""
    page += f"<h1>{totals[-1]*1000:.2f} ms</h1>Summed setup · {len(latest)} fixtures · "
    page += f'{sum(row["calls"] for row in latest.values())} calls</header>'
    page += f"<section><h2>Run history</h2>{history}</section><section><h2>{label}</h2>"
    page += "<table><tr><th>Fixture</th><th>Calls</th><th>Δ calls</th><th>Total ms</th><th>Peak ms</th><th>Review</th></tr>"
    return page + "".join(body) + f"</table><p>{note}</p></section></html>", "\n".join(md)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path, help="JSON files, oldest first")
    parser.add_argument("--html", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    outputs = [p.resolve() for p in (args.html, args.markdown) if p]
    if len(set(outputs)) != len(outputs) or set(outputs).intersection(p.resolve() for p in args.reports):
        parser.error("Choose distinct input and output files")
    try:
        html, md = render([(p.name, load(p)) for p in args.reports])
        for path, content in [(args.html, html), (args.markdown, md)]:
            if path:
                path.write_text(content, encoding="utf-8")
        if not outputs:
            print(md)
    except (OSError, TypeError, KeyError, ValueError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

"""Opt-in fixture timing and setup-count regression checks."""
import inspect
import json
import os
from pathlib import Path
from time import perf_counter

import pytest


def pytest_addoption(parser):
    group = parser.getgroup("fixtureledger")
    group.addoption("--fixture-ledger", action="store_true",
                    help="Show the 15 most expensive fixtures by total setup time")
    group.addoption("--ledger-json", metavar="FILE",
                    help="Save all fixture setup statistics as JSON")
    group.addoption("--ledger-check", metavar="FILE",
                    help="Fail on increased setup counts for known fixtures")


def pytest_configure(config):
    opts = config.option
    if opts.fixture_ledger or opts.ledger_json or opts.ledger_check:
        config.pluginmanager.register(Ledger(config), "fixtureledger-monitor")


def read_counts(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data["version"] != 1 or not isinstance(data["fixtures"], list):
            raise ValueError("unsupported report")
        counts = {}
        for row in data["fixtures"]:
            key, n = row["id"], row["calls"]
            if not isinstance(key, str) or key in counts or type(n) is not int or n < 0:
                raise ValueError("invalid fixture entry")
            counts[key] = n
        return counts
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise pytest.UsageError(f"Cannot read fixture baseline {path}: {exc}") from exc


def identity(definition, root):
    fn = definition.func
    try:
        source = Path(inspect.getfile(fn)).resolve().relative_to(root).as_posix()
    except (TypeError, ValueError, OSError):
        source = getattr(fn, "__module__", "external")
    name = getattr(fn, "__qualname__", type(fn).__name__)
    return f"{source}::{name}[{definition.argname}]"


class Ledger:
    def __init__(self, config):
        self.config = config
        self.worker = hasattr(config, "workerinput")
        self.stats = {}
        self.ids = {}
        self.stack = []
        self.alerts = []
        self.rows = []
        opts = config.option
        self.baseline = {}
        if not self.worker and opts.ledger_check:
            if opts.ledger_json and Path(opts.ledger_json).resolve() == Path(opts.ledger_check).resolve():
                raise pytest.UsageError("Choose a different output file from the baseline")
            self.baseline = read_counts(opts.ledger_check)

    def add(self, key, scope, calls, seconds, peak):
        row = self.stats.setdefault(key, dict(id=key, scope=scope, calls=0,
                                              seconds=0.0, peak=0.0))
        row["calls"] += calls
        row["seconds"] += seconds
        row["peak"] = max(row["peak"], peak)

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_fixture_setup(self, fixturedef, request):
        if fixturedef not in self.ids:
            self.ids[fixturedef] = identity(fixturedef, self.config.rootpath)
        # Dynamic getfixturevalue calls can nest inside another setup hook.
        self.stack.append(0.0)
        start = perf_counter()
        try:
            return (yield)
        finally:
            elapsed = perf_counter() - start
            own = max(0.0, elapsed - self.stack.pop())
            if self.stack:
                self.stack[-1] += elapsed
            self.add(self.ids[fixturedef], fixturedef.scope, 1, own, own)

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node, error):
        for row in getattr(node, "workeroutput", {}).get("fixtureledger", []):
            self.add(row["id"], row["scope"], row["calls"], row["seconds"], row["peak"])

    @pytest.hookimpl(tryfirst=True)
    def pytest_sessionfinish(self, session, exitstatus):
        if self.worker:
            self.config.workeroutput["fixtureledger"] = list(self.stats.values())
            return
        self.rows = sorted(self.stats.values(), key=lambda r: -r["seconds"])
        for row in self.rows:
            key, n = row["id"], row["calls"]
            old = self.baseline.get(key)
            if old is not None and n > old:
                self.alerts.append(f"{key}: {old} -> {n} setups (+{n-old})")
        dest = self.config.option.ledger_json
        if dest:
            path = Path(dest)
            temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                with temporary.open("x", encoding="utf-8") as out:
                    json.dump(dict(version=1, fixtures=self.rows), out, indent=2)
                temporary.replace(path)
            except OSError as exc:
                self.alerts.append(f"Cannot write {path}: {exc}")
        if self.alerts and exitstatus == 0:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED

    def pytest_terminal_summary(self, terminalreporter):
        if self.worker:
            return
        write = terminalreporter.write_line
        total = sum(r["seconds"] for r in self.rows)
        terminalreporter.write_sep("=", f"FixtureLedger | {total:.3f}s summed setup")
        write("    total      peak    calls  scope     fixture")
        for r in self.rows[:15]:
            write(f"{r['seconds']:8.3f}s {r['peak']:8.3f}s {r['calls']:8}  "
                  f"{r['scope']:<9} {r['id']}")
        for alert in self.alerts:
            write(f"FixtureLedger error: {alert}", red=True)

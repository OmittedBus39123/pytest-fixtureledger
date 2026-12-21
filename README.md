# FixtureLedger

[![PyPI](https://img.shields.io/pypi/v/pytest-fixtureledger)](https://pypi.org/project/pytest-fixtureledger/)
[![Monthly downloads](https://img.shields.io/pypi/dm/pytest-fixtureledger)](https://pypi.org/project/pytest-fixtureledger/)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![MIT](https://img.shields.io/badge/license-MIT-teal)](LICENSE)

**Which fixtures cost the most across your entire pytest run?** Rank setup time by fixture, see how often each one runs, and catch unexpected increases in CI.

    python -m pip install -U pytest-fixtureledger
    python -m pytest --fixture-ledger

![Shop demo. Sharing an immutable catalog reduced its setup calls from eight to one.](demo.gif)

## Compare runs offline

In version 0.2 and later, save a snapshot before and after a change. Run the commands from the same directory with the same test selection and worker count.

    python -m pytest --ledger-json before.json
    # Make a change, then repeat the suite
    python -m pytest --ledger-json after.json
    python -m fixtureledger before.json after.json --html report.html --markdown summary.md

Open report.html locally. Pass additional JSON files in chronological order to chart history. Change counts compare the last run with the first. The Markdown summary lists the 15 most expensive current fixtures. Review hints use a 10 ms total threshold and flag repeated work when no single call accounts for 60% of the total. They are prompts for investigation, not proof of a bottleneck.

## Pull request reports

Commit a reviewed fixture-base.json snapshot from main. Add this step after installing the plugin and test dependencies in your existing GitHub Actions pull request job. The report appears in the check summary and needs no write token. Keep the baseline current as tests change.

    - name: Compare fixture setup
      shell: bash
      run: |
        git show "${{ github.event.pull_request.base.sha }}:fixture-base.json" > baseline.json
        python -m pytest --ledger-json current.json
        python -m fixtureledger baseline.json current.json --markdown summary.md
        cat summary.md >> "$GITHUB_STEP_SUMMARY"

Use actions/checkout with fetch-depth set to 0 so the base commit is available. Use a normal pull_request event with read-only contents access. Never run untrusted tests in a privileged publishing job.

## What the numbers mean

In a Windows run of [pluggy 1.6.0](https://github.com/pytest-dev/pluggy/tree/1.6.0/testing), all 124 tests passed. The pm fixture ran 74 times and took 1.02 ms overall. The he_pm fixture ran 14 times and took 1.22 ms. Both totals were small enough to leave alone. These short timings vary between runs.

In the included synthetic shop example, switching only the immutable catalog from function to session scope reduced summed setup from 414 ms to 125 ms in one comparison. The mutable cart still ran eight times. Both runs passed all eight tests. The demo uses artificial delays and does not predict savings in other suites.

## Try the included demo

From the extracted source folder in a Python 3.10+ environment with pytest 8 or 9, run

    python -m pip install .
    python -m pytest examples --fixture-ledger

Look for cart (eight calls) and catalog (one call in serial mode). The demo uses short sleeps to model setup work. Peak is the longest single setup. Follow the file and function name to inspect the fixture. Check whether expensive immutable preparation can be separated from fresh per-test state. Sharing mutable state can break test isolation.

## Use in your repository

Install the plugin in the environment running your tests. From the repository root, record a clean run on the main branch.

    python -m pytest --ledger-json fixture-base.json

Keep the baseline with your project. On a branch or CI runner use the same test selection, dependencies, root directory, and worker settings.

    python -m pytest --ledger-check fixture-base.json --ledger-json current.json

Any option enables the top 15 table. JSON includes every fixture, with id, scope, calls, seconds and peak (seconds). A known fixture with more setup calls makes an otherwise successful run exit with code 1. New and missing IDs are ignored. A missing or invalid baseline is a usage error. Review intentional changes such as new tests before regenerating the baseline. Timing alone never fails CI.

## Measurement limits

- Measures setup hook time, including failed attempts. Excludes teardown, test bodies and cached reuse. Subtracts nested setup hook time for dynamic fixture requests.
- Sums worker time with pytest-xdist. A session fixture can run once per worker. Scheduling can change setup counts even without code changes. Prefer serial runs for strict comparisons. Crashed workers may leave incomplete reports.
- Groups parameters by source path, qualified function and fixture name. External sources use module names. Factory-generated fixtures sharing those identifiers merge. Moving or renaming a fixture can reset its history.
- Reports include source identifiers. Keep them private if those names are sensitive.

## Development

Install with python -m pip install -e . pytest-xdist and run python -m pytest tests. The plugin uses pytest entry point discovery. With automatic plugin loading disabled, explicitly pass -p pytest_fixtureledger when running your suite.

## Motivation

[pytest issue 14852](https://github.com/pytest-dev/pytest/issues/14852) describes shared setup time being charged to the first test. [pytest fixture documentation](https://github.com/pytest-dev/pytest/blob/main/doc/en/how-to/fixtures.rst) explains how scope affects repeated creation. This independent plugin focuses on cumulative costs and setup counts.


# FixtureLedger

Find the setup work slowing down a pytest suite. A shared database may take 3 seconds once. A 20 ms fixture created 1,000 times costs 20 seconds. FixtureLedger ranks both by cumulative cost, then lets CI catch accidental increases in setup calls.

## Install from GitHub

    python -m pip install git+https://github.com/OmittedBus39123/pytest-fixtureledger.git
    python -m pytest --fixture-ledger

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

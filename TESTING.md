# Verification

Tested on an Apple Silicon Mac with Python 3.11, Node 25.2.1 and Google Chrome. The production assets were built with Vite. The container build uses Node 22.

| Check | Result |
| --- | --- |
| `python -m pytest -q` | 23 passed |
| `python reference/pilot.py` | Matches all eight lines of the supplied scikit-learn 1.8.0 pilot |
| `npm ci`, `npm run check`, `npm run build`, `npm audit` | Passed after updating the frontend lock |
| Playwright against a fresh SQLite database using base dependencies and bundled MiniLM | 3 passed |
| Direct CPU MiniLM reference versus bundled fixture scores | 3,616 scores matched exactly, with identical rankings and metrics |
| PostgreSQL loopback smoke | Created a run, repeated the same write, reopened in a separate process and exported saved rows |
| Full local evaluation in a second process | JSON and CSV files matched byte for byte |
| Rendered desktop and mobile inspection | 1440px and 390px, with keyboard focus and a horizontal-overflow assertion |
| Container | Render builds and runs the multi-stage Docker image |
| Structured provider | Mock-only verification. Live inference requires explicit opt-in and credentials |

The Python tests cover the hand-computed shortlist swap, edited-profile XOR, tie thresholds and tie exclusions, rank/score stability of fixed rivals, identity and reorder controls, authored evidence equivalence, ownership, contradictions, clarification outcomes, evaluator inputs, relevance metrics on complete labels, API validation, persistence, row-level exports provider failure handling, shared comparison IDs, cutoff tie summaries and invalid MiniLM manifests. Starlette emits a deprecation warning for the HTTPX-backed test client with this lock.

Playwright changes K, selects a role and method, filters flips, inspects individual trial rows, resets the benchmark, compares methods, downloads JSON and CSV and checks their values against the UI. It tests all three clarification replies and resetting the case. It also checks keyboard entry, the three author links and no body overflow at 390px. The rendered UI was inspected with real local records.

## Run the checks

From the project root, after following the installation steps in [README.md](README.md):

```sh
python -m pytest -q
npm --prefix web run check
npm --prefix web run build
(cd web && npx playwright install chromium)
```

Start the production build in one terminal using an empty database filename for a clean run:

```sh
DATABASE_URL=sqlite:///./candidate101-smoke.sqlite3 \
  python -m uvicorn candidate101.api:app --host 127.0.0.1 --port 8765
```

In a second terminal:

```sh
npm --prefix web test
```

Use `C101_TEST_URL` for a different port. To use an already installed Chrome, set `C101_CHROME` to its executable path. To recapture screenshots, set `C101_SCREENSHOTS=../screenshots` for the Playwright command. [Desktop](screenshots/benchmark.png) · [Mobile](screenshots/mobile.png) · [Clarification](screenshots/evidence.png)

The shipped vector bundle supports repeatable exports with the base Python dependencies:

```sh
python -m candidate101 evaluate --semantic --out results-first
python -m candidate101 evaluate --semantic --out results-second
diff -qr results-first results-second
```

## Completion checklist

- [x] Port the pilot and generate the expanded fixture ledger.
- [x] Implement paired ranking, controls, three local methods and evidence clarification.
- [x] Build the bounded API, persistence, exports and responsive research interface.
- [x] Add and mock-test the explicitly enabled provider CLI.
- [x] Verify fresh local runs, browser workflows, PostgreSQL storage and repeatable exports.
- [x] Document setup, results, limitations and the Docker deployment path.

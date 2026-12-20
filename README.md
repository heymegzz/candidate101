# Candidate #101

**Same work. Different wording. Same shortlist?**

Candidate #101 is an independent experiment with synthetic data. Each trial replaces one profile with an alternative text and ranks it against the original pool. A separate case tests what happens when a reply supplies missing evidence. The app opens on the computed eight-profile pilot with a shortlist of three.

## Run locally on macOS

Use Python 3.11 and Node 22 or later. The default path uses SQLite and runs offline after dependency installation.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
python -m uvicorn candidate101.api:app --host 127.0.0.1 --port 8000
```

Open [the local app](http://127.0.0.1:8000). For frontend development, run `npm --prefix web run dev` alongside the API on port 8000 and open [Vite](http://localhost:5173).

## 60-second walkthrough

1. Start on P1. Read its original and revised text, then follow the rank line across K=3. The comparison names both profiles that changed shortlist membership.
2. Switch **Text change** to **Reorder only**. Compare the result with **Paraphrase**. Change K, choose another fixture pool or scoring method, and open the paired-trial table. **Flips only** narrows inspection. **Reset** returns to the pilot.
3. Open **Missing evidence** and try each synthetic reply. Compare the criterion quotes and score intervals. **Reset reply** restores the starting evidence.
4. Open **Method & limits** to inspect run settings and compare methods on shared valid pairs. The JSON and CSV buttons download the current run, including rows for the controls and exclusions.

## Reproduce the evaluation

```sh
python reference/pilot.py
python -m candidate101 evaluate --out results-local
python -m pytest -q
```

`results/` contains the K=3 reports generated with all three local methods. Pilot and expanded results remain separate. The shared-pair report intersects valid IDs within each role and transformation. The compact [results report](RESULTS.md) summarizes the generated records.

The three expanded roles each have four criteria with weights summing to one and 12 profiles. Seed 101 assigns anonymous IDs by shuffling a fixed set of evidence-state patterns. `reference/author_fixtures.py` renders those authored statements, permutations and paraphrases into JSON. The pilot script and its supplied output are preserved verbatim under `reference/`. The expanded fixture JSON includes criterion-linked phrase pairs, a provisional review field and optional reference labels. Flag a pair as `ambiguous` to remove it from paraphrase aggregates and retain its exclusion record. As a factual edit, changing assistance into independent deployment belongs outside the matched-pair benchmark.

TF-IDF uses default unigram tokenization and smoothed inverse document frequency. Each role fit is frozen over its query and its original, paraphrase and sentence-permutation texts. The pilot reproduces the supplied two-form fit. Identical and removal controls remain outside the fit. Cosine is the normalized dot product. Candidates rank by descending unrounded score and ascending numeric ID. Scores within `1e-12` across K and K+1 flag the boundary as tied. Per-trial exports provide both full rankings, the score at K and the edited profile's signed distance from it.

The offline evidence scorer reads sentences with explicit role-specific action, topic and context cues. It has separate precedence rules for denial, assistance and personal action. Matching clauses keep their parent sentence as a literal quote. Competing positive and negative claims use a conservative lower bound and a conflict explanation. Weighted intervals use supported=1, partial=0.5, contradicted=0 and unknown=[0,1]. Weighted coverage is the sum of weights with a non-unknown status. The full ledger and labels are excluded from scorer input. Expanded reference relevance requires three supported criteria and no contradiction, with unresolved profiles carrying null labels. Precision@K and recall@K are emitted only for fully labelled pools.

### Optional local semantic model

Use a clean Python 3.11 environment for the extended lock. The following command explicitly downloads the pinned MiniLM snapshot. Subsequent inference reads local files on CPU.

```sh
python -m pip install -r requirements-semantic.txt
python -m candidate101 download-model
python -m candidate101 evaluate --semantic --out results-semantic
```

The adapter uses mean pooling, 256-token truncation, L2 normalization and cosine. Embeddings are cached in-process by text and pinned revision. A missing library, manifest mismatch or incomplete snapshot appears in **Method & limits**. Set `C101_MODEL_DIR` to point to an installed snapshot and restart the API to make the method selectable.

### Optional structured LLM evaluator

This CLI sends only synthetic fixture text and visible criterion descriptions when explicitly enabled. Set `C101_ALLOW_REMOTE=1`, `C101_LLM_MODEL` to a specific supported model ID, and `OPENAI_API_KEY` in the shell environment before running:

```sh
python -m candidate101 llm --role pilot --k 3 --cap 60 --out results-provider
```

The adapter uses the Responses API with strict structured output and a 20-second timeout. The provider selects literal sentence quotes. The local rubric validates quote support and computes bounds. Two uncached evaluations of each original measure unchanged-input variation before paired evaluation. A repeat failure produces an error record and aborts the wording comparison. Trial failures have their own row status. Request count is capped, and successful paired evaluations are cached for the CLI process. The app exposes a disabled LLM option explaining the CLI requirements. Verification used a mock transport.

## API, storage and deployment

- `GET /api/health`, `GET /api/roles`, `GET /api/methods` and `GET /api/default` report health, the bounded case inventory and the startup benchmark.
- `POST /api/runs` accepts `{"role":"pilot","method":"tfidf","k":3}`. `GET /api/runs/{id}` and `GET /api/runs/{id}/export?format=json|csv` return the stored results. The OpenAPI explorer is at `/docs`.
- `POST /api/clarify` accepts `{"reply":null}` for baseline or one of `owned`, `teammate`, `unsure`. Replies are case-scoped and never written into the benchmark database.
- SQLite defaults to `.candidate101/runs.sqlite3`. SQLAlchemy also accepts a `DATABASE_URL` such as `postgresql+psycopg://user:password@host/database`. IDs derive from result content, and creation timestamps live in a separate database column. One row is written per distinct record. Supply a persistent filesystem or a PostgreSQL database for retention.

The multi-stage Dockerfile builds the Vite assets and serves them and the API on the same origin as an unprivileged user.

```sh
docker build -t candidate101 .
docker run --rm -p 127.0.0.1:8000:8000 -v candidate101-data:/data candidate101
```

Set `DATABASE_URL` at container runtime to use PostgreSQL. The default image serves the bounded offline methods and exposes a health check. `.env.example` documents runtime variables. For an explicit SQLite path, create its writable parent before startup. Use your platform's environment configuration for credentials.

## Interpretation and sources

The fixture set is small and authored. The expanded rubric and the text variants share vocabulary by design, so rubric stability on the expanded set can overstate its generalization. The frozen lexical fit sees the full fixture corpus, which is appropriate for this closed paired comparison. Its results do not estimate performance on future resumes. The removal control tests response to omitted evidence and the clarification case tests the opposite intervention. Neither contributes to the paraphrase result. Real hiring accuracy, fairness and individual applicant quality are outside the measurements.

Chen and Xiao study competence-preserving presentation changes in LLM screening. Candidate #101 uses a smaller text-only fixture set, swaps one profile per trial, and adds offline scoring baselines plus a separate clarification case. [Presentation sensitivity preprint](https://arxiv.org/abs/2609.16517)

Lakkaraju and colleagues show how observed outcomes can depend on which cases an earlier decision-maker selects. Here, unresolved reference labels stay null and suppress relevance metrics for the affected pool. [The Selective Labels Problem](https://www.cs.cornell.edu/home/kleinber/kdd17-selective.pdf)

Elip's public materials describe its own candidate preferences, review practices and automated shortlisting. They served as product context. This application uses its own synthetic fixtures and scoring methods. [Questions](https://tryelip.ai/questions) · [Fairness](https://tryelip.ai/fairness) · [Privacy policy §7](https://tryelip.ai/privacy)

Implementation references. [TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html) · [Cosine similarity](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html) · [Sentence Transformers search](https://www.sbert.net/examples/sentence_transformer/applications/semantic-search/README.html) · [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) · [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) · [Playwright downloads](https://playwright.dev/docs/downloads)

See [TESTING.md](TESTING.md) for verification commands and [screenshots](screenshots/) for the rendered application.

### Render reviewer demo

The included Render Blueprint defines a free Docker web service with the API health endpoint. Connect this repository to a Render workspace and create a Blueprint from `render.yaml`. The demo keeps SQLite on the service filesystem, so saved runs are recreated after a restart or redeploy. The benchmark can reproduce them from the same fixture settings. Free services may take time to wake after inactivity. [Render free service limits](https://render.com/docs/free)

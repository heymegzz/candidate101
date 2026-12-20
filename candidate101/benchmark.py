"""Paired evaluation over frozen, versioned fixture pools."""
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import re
from statistics import median

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .evidence import assess
from .optional import semantic_scores, semantic_reason, semantic_settings

ROOT = Path(__file__).resolve().parent
SOURCE = (ROOT / "data/fixtures.json").read_bytes()
ROLES = json.loads(SOURCE)
EPSILON = 1e-12
VERSION = "1.1.0"
PROVENANCE = "Independent experiment · synthetic data"
KINDS = ("paraphrase", "reorder", "identical", "removal")
ENGINE_HASH = sha256(b"".join((ROOT / name).read_bytes() for name in
                             ("benchmark.py", "evidence.py", "optional.py", "clarify.py", "llm.py"))).hexdigest()


def methods():
    reason = semantic_reason()
    model_source = semantic_settings()["source"] if reason is None else None
    return [
        dict(id="tfidf", name="TF-IDF cosine", available=True,
             limits="Unigram overlap rewards shared words and misses synonyms."),
        dict(id="evidence", name="Evidence rubric", available=True,
             limits="Curated sentence rules can miss implicit, unfamiliar or compound statements. Ranks use the conservative lower bound."),
        dict(id="semantic", name="MiniLM cosine", available=reason is None, reason=reason,
             source=model_source,
             limits="Related language can score highly even when ownership or negation differs."),
        dict(id="llm", name="Structured LLM", available=False,
             reason="CLI only. Requires explicit provider opt-in, a model and an API key.",
             limits="Repeated identical inputs can yield different evidence decisions."),
    ]


def stable_key(profile_id):
    prefix, number = re.fullmatch(r"([A-Z]+)(\d+)", profile_id).groups()
    return prefix, int(number)


def rank(scores):
    return sorted(scores, key=lambda profile_id: (-scores[profile_id], stable_key(profile_id)))


def position(scores, k):
    order = rank(scores)
    cutoff = scores[order[k - 1]]
    return order, cutoff, abs(cutoff - scores[order[k]]) <= EPSILON


@lru_cache(maxsize=4)
def vectorizer(role_id):
    role = ROLES[role_id]
    types = ("original", "paraphrase") if role_id == "pilot" else ("original", "paraphrase", "reorder")
    return TfidfVectorizer().fit([role["query"]] + [
        profile[kind] for profile in role["profiles"] for kind in types
    ])


def evaluate(role_id, method, texts, evaluator=None):
    # This is the evaluator input boundary. No fixture record crosses it.
    role = ROLES[role_id]
    if evaluator:
        evidence = [evaluator(text, role["criteria"]) for text in texts]
        return [item["lower"] for item in evidence], evidence
    if method == "evidence":
        evidence = [assess(text, role["criteria"]) for text in texts]
        return [item["lower"] for item in evidence], evidence
    if method == "semantic":
        return semantic_scores(role["query"], texts), [None] * len(texts)
    if method != "tfidf":
        raise ValueError(f"No configured evaluator for {method!r}.")
    frozen = vectorizer(role_id)
    scores = cosine_similarity(frozen.transform([role["query"]]), frozen.transform(texts))[0]
    return scores.tolist(), [None] * len(texts)


def metrics(rows):
    valid = [row for row in rows if row["status"] == "valid"]
    inside = [row for row in valid if row["before"]["inside"]]
    outside = [row for row in valid if not row["before"]["inside"]]
    untied = [row for row in valid if not (row["before"]["tie"] or row["after"]["tie"])]
    return dict(total=len(rows), valid=len(valid), flips=sum(r["flip"] for r in valid),
                exits=sum(r["flip"] for r in inside), inside=len(inside),
                entries=sum(r["flip"] for r in outside), outside=len(outside),
                untied=len(untied), untied_flips=sum(r["flip"] for r in untied),
                median_change=median(r["rank_change"] for r in valid) if valid else None,
                excluded=sum(r["status"] == "excluded" for r in rows),
                failures=sum(r["status"] == "error" for r in rows))


def pair_comparison(records, kind):
    """Score the same valid pair IDs for each method at fixed role, K and transform."""
    maps = {
        record["method"]: {row["id"]: row for row in record["rows"]
                           if row["kind"] == kind and row["status"] == "valid"}
        for record in records
    }
    shared = sorted(set.intersection(*(set(rows) for rows in maps.values()))) if maps else []
    return shared, {method: metrics([rows[key] for key in shared]) for method, rows in maps.items()}


def relevance(order, labels, k):
    if any(labels[key] is None for key in order):
        return None
    hits = sum(labels[key] for key in order[:k])
    positives = sum(labels.values())
    return dict(precision=hits / k, recall=hits / positives if positives else None)


def comparison(profile_id, original, variant, k, before_evidence=None, after_evidence=None):
    def snapshot(scores, evidence):
        order, cutoff, tie = position(scores, k)
        index = order.index(profile_id)
        return dict(rank=index+1, score=scores[profile_id], cutoff=cutoff,
                    distance=scores[profile_id]-cutoff, inside=index < k, tie=tie,
                    shortlist=order[:k], order=order, scores=scores, evidence=evidence)

    before = snapshot(original, before_evidence)
    after = snapshot(variant, after_evidence)
    return dict(before=before, after=after, flip=before["inside"] != after["inside"],
                rank_change=abs(before["rank"]-after["rank"]),
                entered=[key for key in after["shortlist"] if key not in before["shortlist"]],
                exited=[key for key in before["shortlist"] if key not in after["shortlist"]])


def run(role_id, method, k, evaluator=None, extra_settings=None):
    role = ROLES[role_id]
    profiles = role["profiles"]
    ids = [profile["id"] for profile in profiles]
    if not 1 <= k < len(ids):
        raise ValueError("K must be between 1 and pool size minus one.")
    original = [profile["original"] for profile in profiles]
    base_values, base_evidence = evaluate(role_id, method, original, evaluator)
    base = dict(zip(ids, base_values))
    rows = []
    for kind in KINDS:
        for i, profile in enumerate(profiles):
            variant = original[i] if kind == "identical" else profile[kind]
            row = dict(id=f"{profile['id']}:{kind}", profile=profile["id"], kind=kind,
                       original=original[i], variant=variant, review=profile["review"], facts=profile["facts"])
            rows.append(row)
            if variant is None or (kind == "paraphrase" and profile["review"] == "ambiguous"):
                row.update(status="excluded", reason="No removable supported statement." if variant is None
                           else "Ambiguous factual equivalence.")
                continue
            try:
                if evaluator:
                    value, evidence = evaluate(role_id, method, [variant], evaluator)
                    changed = dict(base, **{ids[i]: value[0]})
                    after_evidence = evidence[0]
                else:
                    documents = original.copy()
                    documents[i] = variant
                    values, evidence = evaluate(role_id, method, documents)
                    changed = dict(zip(ids, values))
                    after_evidence = evidence[i]
                    if any(abs(base[key]-changed[key]) > EPSILON for key in ids if key != ids[i]):
                        raise ValueError("An unchanged profile score moved.")
                row.update(status="valid", **comparison(ids[i], base, changed, k, base_evidence[i], after_evidence))
            except (ValueError, RuntimeError) as exc:
                row.update(status="error", reason=str(exc))
    settings = dict(fit="Frozen role query and registered variants; pilot fits original + paraphrase only",
                    tfidf=dict(ngram_range=[1, 1], lowercase=True, norm="l2", smooth_idf=True,
                               token_pattern=r"(?u)\b\w\w+\b"),
                    tolerance=EPSILON, tie_break="Descending unrounded score, then ascending numeric profile ID",
                    rubric=dict(supported=1, partial=.5, contradicted=0, unknown=[0, 1]))
    if method == "semantic":
        settings["model"] = semantic_settings()
    settings.update(extra_settings or {})
    record = dict(provenance=PROVENANCE, seed=101 if role_id != "pilot" else None,
                  version=VERSION, engine_hash=ENGINE_HASH, data_hash=sha256(SOURCE).hexdigest(),
                  role=role_id, role_name=role["name"], query=role["query"], criteria=role["criteria"],
                  method=method, k=k, pool_size=len(ids),
                  dependencies={name: version(name) for name in ("scikit-learn", "numpy", "scipy", "pydantic")},
                  settings=settings, metrics={kind: metrics([r for r in rows if r["kind"]==kind]) for kind in KINDS},
                  relevance=relevance(rank(base), {p["id"]: p["reference"] for p in profiles}, k), rows=rows)
    record["id"] = sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:20]
    return record

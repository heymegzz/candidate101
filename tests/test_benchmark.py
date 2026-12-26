from collections import Counter
import re

import pytest

from candidate101 import benchmark as bench
from candidate101.clarify import clarify
from candidate101.evidence import assess


def test_pilot_regression():
    run = bench.run("pilot", "tfidf", 3)
    rows = {r["profile"]: r for r in run["rows"] if r["kind"] == "paraphrase"}
    assert run["metrics"]["paraphrase"]["flips"] == 3
    for person, before, after in [("P1", 1, 6), ("P3", 2, 8), ("P6", 3, 6)]:
        assert (rows[person]["before"]["rank"], rows[person]["after"]["rank"]) == (before, after)
    assert rows["P1"]["before"]["score"] == pytest.approx(.595, abs=.0005)
    assert rows["P1"]["after"]["score"] == pytest.approx(.151, abs=.0005)
    removal = next(r for r in bench.run("pilot", "evidence", 3)["rows"] if r["id"] == "P1:removal")
    assert removal["after"]["score"] < removal["before"]["score"]


@pytest.mark.parametrize("role", bench.ROLES)
@pytest.mark.parametrize("method", ["tfidf", "evidence"])
def test_frozen_pools_and_controls(role, method):
    result = bench.run(role, method, 3)
    assert result == bench.run(role, method, 3)
    assert result["metrics"]["paraphrase"]["valid"] == len(bench.ROLES[role]["profiles"])
    for row in result["rows"]:
        if row["status"] == "valid":
            assert set(row["before"]["order"]) == set(row["after"]["order"])
            for pid, value in row["before"]["scores"].items():
                if pid != row["profile"] or row["kind"] == "identical" or (row["kind"] == "reorder" and method == "tfidf"):
                    assert row["after"]["scores"][pid] == pytest.approx(value, abs=bench.EPSILON)
            if row["kind"] in ("identical", "reorder"):
                assert row["flip"] is False
            if row["kind"] == "removal" and method == "evidence" and role != "pilot":
                assert row["after"]["score"] < row["before"]["score"]
            for phase, source in [("before", row["original"]), ("after", row["variant"])]:
                if row[phase]["evidence"]:
                    assert all(quote in source for item in row[phase]["evidence"]["criteria"] for quote in item["quotes"])


def test_fixture_ledger_and_isolation():
    for name in ("search", "backend", "analytics"):
        role = bench.ROLES[name]
        assert sum(c["weight"] for c in role["criteria"]) == pytest.approx(1)
        assert len({p["original"] for p in role["profiles"]}) == 12
        for profile in role["profiles"]:
            assert Counter(profile["original"].split()) == Counter(profile["reorder"].split())
            actual = assess(profile["original"], role["criteria"])
            rewrite = assess(profile["paraphrase"], role["criteria"])
            for first, second in zip(actual["criteria"], rewrite["criteria"]):
                expected = next((fact["state"] for fact in profile["facts"] if fact["criterion"] == first["id"]), "unknown")
                assert first["status"] == second["status"] == expected
    received = []
    def spy(text, criteria):
        assert isinstance(text, str)
        assert all(set(c) == {"id", "label", "weight", "topic", "context", "action", "question"} for c in criteria)
        received.append(text)
        return assess(text, criteria)

    bench.run("backend", "llm", 3, spy)
    assert all(not re.search(r"\bB\d\d\b|provisional", text) for text in received)


def test_ambiguous_pair_is_excluded(monkeypatch):
    profile = bench.ROLES["backend"]["profiles"][0]
    monkeypatch.setitem(profile, "review", "ambiguous")
    monkeypatch.setitem(profile, "paraphrase", "I deployed the service to staging.")
    result = bench.run("backend", "evidence", 3)
    assert result["metrics"]["paraphrase"]["excluded"] == 1
    assert result["metrics"]["reorder"]["excluded"] == 0


def test_hand_check_tie_and_denominators():
    original = dict(A1=.9, B1=.8, C1=.7, D1=.6)
    changed = dict(original, B1=.65)
    flip = bench.comparison("B1", original, changed, 2)
    assert flip["flip"] and flip["exited"] == ["B1"] and flip["entered"] == ["C1"]
    assert flip["rank_change"] == 1
    assert bench.comparison("A1", original, dict(original, A1=.85), 2)["flip"] is False
    tied = bench.comparison("P2", {"P2": 1e-14, "P10": 0}, {"P2": 0, "P10": 0}, 1)
    assert tied["before"]["tie"] and tied["after"]["tie"] and not tied["flip"]
    report = bench.metrics([dict(flip, status="valid"), dict(tied, status="valid"), {"status":"error"}])
    assert (report["valid"], report["flips"], report["inside"], report["outside"], report["untied"], report["failures"]) == (2, 1, 2, 0, 1, 1)
    assert bench.metrics([])["median_change"] is None


def test_precision_recall_requires_complete_labels():
    order = ["A1", "B1", "C1"]
    assert bench.relevance(order, dict(A1=True, B1=False, C1=True), 2) == dict(precision=.5, recall=.5)
    assert bench.relevance(order, dict(A1=True, B1=None, C1=True), 2) is None
    assert bench.relevance(order, dict(A1=False, B1=False, C1=False), 2)["recall"] is None


def test_ownership_negation_and_unknown():
    criteria = bench.ROLES["backend"]["criteria"]
    unknown = assess("My GitHub lists the HTTP API and staging deployment. I built a guide for service deployment.", criteria)
    assert unknown["lower"] == 0 and unknown["upper"] == 1 and unknown["coverage"] == 0
    report = assess("I did not deploy the service to staging. I helped test an HTTP API.", criteria)
    assert report["criteria"][3]["status"] == "contradicted"
    assert report["criteria"][0]["status"] == "partial"
    assert report["lower"] == pytest.approx(.15)
    assert report["upper"] == pytest.approx(.65)


@pytest.mark.parametrize("reply, state, flip", [
    ("owned", "supported", True), ("teammate", "contradicted", False), ("unsure", "unknown", False),
])
def test_clarification(reply, state, flip):
    answer = clarify(reply)
    assert answer["before"]["evidence"]["criteria"][0]["status"] == "unknown"
    assert answer["after"]["evidence"]["criteria"][0]["status"] == state
    assert answer["flip"] == flip
    if reply == "unsure":
        assert answer["before"] == answer["after"]


@pytest.mark.parametrize("reply, expected", [
    ("I wrote no joins.", "contradicted"),
    ("I wrote no SQL joins.", "contradicted"),
    ("I implemented none of the joins.", "contradicted"),
    ("I didn’t implement any SQL joins.", "contradicted"),
    ("My teammate implemented all SQL joins.", "contradicted"),
    ("I implemented SQL joins.", "supported"),
    ("I was responsible for writing the SQL joins.", "supported"),
    ("I never wrote Java, but I wrote the joins.", "supported"),
    ("I helped review SQL joins.", "partial"),
    ("I wrote a query.", "unknown"),
    ("I did not review SQL joins.", "unknown"),
    ("I wrote the wrong joins.", "unknown"),
    ("I wrote documentation about SQL joins.", "unknown"),
    ("I don't remember.", "unknown"),
])
def test_sql_claims_in_worked_example(reply, expected):
    source = clarify()["original"]
    result = assess(f"{source} {reply}", bench.ROLES["analytics"]["criteria"])
    joins = result["criteria"][0]
    assert joins["status"] == expected
    assert joins["quotes"] == ([] if expected == "unknown" else [reply])
    assert result["lower"] == pytest.approx(.65 + joins["lower"])
    assert result["upper"] == pytest.approx(.65 + joins["upper"])
    assert joins["lower"] == {"supported": .35, "partial": .175}.get(expected, 0)
    assert joins["upper"] == (.35 if expected == "unknown" else joins["lower"])


def test_conflicting_ownership_retains_both_quotes_and_uncertainty():
    claims = ["I implemented SQL joins.", "I wrote no joins."]
    result = assess(" ".join(claims), bench.ROLES["analytics"]["criteria"])
    joins = result["criteria"][0]
    assert joins["quotes"] == claims
    assert (joins["lower"], joins["upper"]) == (0, .35)


def test_denial_scoped_to_action():
    result = assess("I built no Python APIs but I measured retrieval recall.", bench.ROLES["search"]["criteria"])
    assert [item["status"] for item in result["criteria"]] == [
        "contradicted", "unknown", "supported", "unknown"
    ]


@pytest.mark.parametrize("third_id, should_ask", [("A03", False), ("A05", True)])
def test_question_selection_respects_id_tie_break(monkeypatch, third_id, should_ask):
    role = bench.ROLES["analytics"]
    case = next(p for p in role["profiles"] if p["id"] == "A04")
    full = case["original"] + " I implemented SQL joins."
    rivals = [{"id": pid, "original": full, "facts": []} for pid in ["A01", "A02", third_id]]
    monkeypatch.setitem(role, "profiles", [case, *rivals, {"id": "A06", "original": "", "facts": []}])
    assert bool(clarify()["question"]) is should_ask

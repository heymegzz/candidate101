import csv
from io import StringIO

from fastapi.testclient import TestClient
import httpx
import pytest

from candidate101.api import create_app
from candidate101.benchmark import ROLES
from candidate101.llm import Adapter


def test_api_and_persistence(tmp_path):
    url = f"sqlite:///{tmp_path / 'runs.sqlite3'}"
    with TestClient(create_app(url)) as client:
        assert client.get("/api/health").json()["status"] == "ok"
        record = client.get("/api/default").json()
        assert record["role"] == "pilot"
        assert len(client.get("/api/roles").json()) == 4
        methods = {m["id"]: m for m in client.get("/api/methods").json()}
        if not methods["semantic"]["available"]:
            assert client.post("/api/runs", json=dict(role="pilot", method="semantic", k=3)).status_code == 422
        for data in [dict(role="pilot", method="tfidf", k=8), dict(role="pilot", method="llm", k=3),
                     dict(role="invalid", method="evidence", k=3), dict(role="pilot", method="tfidf", k=True),
                     dict(role="pilot", method="tfidf", k=3, text="freeform")]:
            assert client.post("/api/runs", json=data).status_code == 422
        result = client.post("/api/runs", json=dict(role="backend", method="evidence", k=2)).json()
        route = f"/api/runs/{result['id']}"
        assert client.get(route).json() == result
        assert client.get(f"{route}/export?format=json").json() == result
        export = client.get(f"{route}/export?format=csv")
        assert "attachment" in export.headers["content-disposition"]
        rows = list(csv.DictReader(StringIO(export.text)))
        assert len(rows) == 48
        first = result["rows"][0]
        assert float(rows[0]["after_score"]) == first["after"]["score"]
        assert rows[0]["pair"] == first["id"]
        assert client.get("/api/runs/" + "0"*20).status_code == 404
        assert client.get(f"{route}/export?format=pdf").status_code == 422
        assert client.post("/api/clarify", json={"reply": "unsure"}).status_code == 200
        assert client.post("/api/clarify", json={"reply": "freeform"}).status_code == 422
    with TestClient(create_app(url)) as client:
        assert client.get(route).json() == result


def test_mock_structured_adapter(monkeypatch):
    import json

    monkeypatch.delenv("C101_ALLOW_REMOTE", raising=False)
    with pytest.raises(RuntimeError, match="requires"):
        Adapter(2)
    monkeypatch.setenv("C101_ALLOW_REMOTE", "1")
    monkeypatch.setenv("C101_LLM_MODEL", "mock")
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    criteria = ROLES["analytics"]["criteria"]
    original = "I wrote the joins and verified the results."
    responses = iter([original, "I wrote an invented quote."])
    def handler(request):
        schema = json.loads(request.content)
        assert schema["store"] is False and schema["text"]["format"]["strict"] is True
        output = {"criteria": [dict(id=c["id"], quotes=[next(responses)] if c["id"] == "c1" else [])
                               for c in criteria]}
        return httpx.Response(200, json={"status": "completed", "output": [
            {"type": "message", "content": [{"type": "output_text", "text": json.dumps(output)}]}]})

    adapter = Adapter(2, transport=httpx.MockTransport(handler))
    with adapter.client:
        assert adapter(original, criteria)["lower"] == .35
        assert adapter(original, criteria)["lower"] == .35
        with pytest.raises(ValueError, match="nonliteral"):
            adapter(original, criteria, fresh=True)
        with pytest.raises(RuntimeError, match="cap"):
            adapter(original, criteria, fresh=True)


def test_live_comparison_uses_shared_trials_and_ties(tmp_path):
    url = f"sqlite:///{tmp_path / 'comparison.sqlite3'}"
    with TestClient(create_app(url)) as client:
        response = client.get("/api/compare", params=dict(role="pilot", k=3, kind="paraphrase"))
        assert response.status_code == 200
        pair_report = response.json()
        rows = {row["method"]: row for row in pair_report["rows"]}
        assert set(rows) == {"tfidf", "evidence", "semantic"}
        assert len(pair_report["pair_ids"]) == 8
        assert (rows["tfidf"]["flips"], rows["tfidf"]["cutoff_ties"]) == (3, 0)
        assert (rows["semantic"]["flips"], rows["semantic"]["valid"]) == (3, 8)
        assert (rows["evidence"]["flips"], rows["evidence"]["cutoff_ties"], rows["evidence"]["untied_flips"]) == (1, 1, 0)
        assert client.get("/api/compare?role=pilot&k=8&kind=removal").status_code == 422
        assert client.get("/api/compare?role=pilot&k=3&kind=anything").status_code == 422
        removal = client.get("/api/compare?role=pilot&k=3&kind=removal").json()
        assert len(removal["pair_ids"]) == 4
        assert {row["valid"] for row in removal["rows"]} == {4}

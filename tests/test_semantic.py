import json

import numpy as np
import pytest

from candidate101 import optional
from candidate101.benchmark import ROLES, run


def test_bundle_scores_without_local_model(monkeypatch):
    def unexpected(*args):
        raise AssertionError("Precomputed scoring must not load the model.")

    monkeypatch.setattr(optional, "embedding", unexpected)
    model = optional.semantic_settings()
    assert model["source"] == "precomputed"
    assert model["fixture_sha256"] == optional.digest(optional.FIXTURES.read_bytes())
    bundle, reason = optional.bundled_embeddings()
    assert reason is None
    _, vectors = bundle
    role = ROLES["pilot"]
    query, text = role["query"], role["profiles"][0]["original"]
    q, v = (vectors[optional.text_id(item)] for item in (query, text))
    assert optional.semantic_scores(query, [text])[0] == pytest.approx(
        np.dot(q, v) / (np.linalg.norm(q) * np.linalg.norm(v)), abs=1e-6
    )
    assert run("pilot", "semantic", 3)["metrics"]["paraphrase"]["flips"] == 3
    with pytest.raises(ValueError, match="absent"):
        optional.semantic_scores(query, ["A text outside the fixed fixtures"])


@pytest.mark.parametrize("field", ["fixture_sha256", "vectors_sha256"])
def test_stale_or_corrupt_bundle_is_unavailable(tmp_path, monkeypatch, field):
    manifest = json.loads(optional.MANIFEST.read_bytes())
    manifest[field] = "invalid"
    altered = tmp_path / "minilm.json"
    altered.write_text(json.dumps(manifest))
    monkeypatch.setattr(optional, "MANIFEST", altered)
    monkeypatch.setattr(optional, "local_model_reason", lambda: "No local model installed.")
    optional.bundled_embeddings.cache_clear()
    try:
        assert "integrity validation" in optional.semantic_reason()
    finally:
        optional.bundled_embeddings.cache_clear()

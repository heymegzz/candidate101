"""Pinned MiniLM inference and verified precomputed fixture embeddings."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from importlib.metadata import version
from importlib.util import find_spec
import json
import os
from pathlib import Path

import numpy as np

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
DATA = Path(__file__).resolve().parent / "data"
MANIFEST = DATA / "minilm.json"
VECTORS = DATA / "minilm.npz"
FIXTURES = DATA / "fixtures.json"
DIMENSIONS = 384
TEXT_FIELDS = ("original", "paraphrase", "reorder", "removal")


def digest(data):
    return sha256(data).hexdigest()


def text_id(text):
    return digest(text.encode("utf-8"))


def fixture_texts(fixtures):
    roles = json.loads(fixtures)
    return sorted(
        {role["query"] for role in roles.values()} |
        {p[field] for role in roles.values() for p in role["profiles"]
         for field in TEXT_FIELDS if p.get(field) is not None},
        key=text_id,
    )


def model_configuration():
    return dict(id=MODEL, revision=REVISION, pooling="mean", max_tokens=256,
                normalization="L2", dimensions=DIMENSIONS)


@lru_cache(maxsize=1)
def bundled_embeddings():
    """Validate the shipped bundle once per worker before advertising availability."""
    try:
        manifest = json.loads(MANIFEST.read_bytes())
        source = FIXTURES.read_bytes()
        archive = VECTORS.read_bytes()
        if (manifest["format"] != 1 or manifest["fixture_sha256"] != digest(source)
                or manifest["vectors_sha256"] != digest(archive)
                or any(manifest["model"][key] != value for key, value in model_configuration().items())):
            raise ValueError("The MiniLM bundle does not match this model or fixture version.")
        ids = [text_id(text) for text in fixture_texts(source)]
        if manifest["text_ids"] != ids:
            raise ValueError("The MiniLM bundle does not cover every registered text.")
        with np.load(BytesIO(archive), allow_pickle=False) as payload:
            matrix = payload["embeddings"]
        if (matrix.shape != (len(ids), DIMENSIONS) or matrix.dtype != np.float32
                or not np.isfinite(matrix).all()
                or not np.allclose(np.linalg.norm(matrix, axis=1), 1, atol=1e-6, rtol=0)):
            raise ValueError("The MiniLM bundle must contain finite, normalized float32 vectors.")
        matrix.setflags(write=False)
        return (manifest, dict(zip(ids, matrix))), None
    except FileNotFoundError:
        return None, "The precomputed MiniLM bundle is missing."
    except (OSError, ValueError, TypeError, KeyError):
        return None, "The precomputed MiniLM bundle failed model, fixture or integrity validation."


def precompute():
    reason = local_model_reason()
    if reason:
        raise RuntimeError(reason)
    source = FIXTURES.read_bytes()
    texts = fixture_texts(source)
    matrix = np.stack([embedding(REVISION, text) for text in texts]).astype(np.float32)
    output = BytesIO()
    np.savez_compressed(output, embeddings=matrix)
    archive = output.getvalue()
    manifest = dict(format=1, fixture_sha256=digest(source), vectors_sha256=digest(archive),
                    model=local_settings(), text_ids=[text_id(text) for text in texts])
    VECTORS.write_bytes(archive)
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    bundled_embeddings.cache_clear()
    print(f"Generated {len(texts)} vectors · {len(archive):,} bytes · {manifest['vectors_sha256']}")


def model_path():
    return Path(os.getenv("C101_MODEL_DIR", ".candidate101/minilm"))


def local_model_reason():
    if not find_spec("sentence_transformers"):
        return "Install the optional semantic dependencies first."
    manifest = model_path() / "candidate101-model.json"
    if not manifest.is_file():
        return "The pinned MiniLM snapshot has not been installed. See the setup command."
    try:
        if json.loads(manifest.read_text()) != {"model": MODEL, "revision": REVISION}:
            return "The installed model manifest does not match the pinned revision."
    except (OSError, ValueError):
        return "The installed model manifest could not be read."
    if not (model_path() / "model.safetensors").is_file():
        return "The pinned MiniLM snapshot is incomplete."
    return None


def download():
    from huggingface_hub import snapshot_download

    path = model_path()
    snapshot_download(MODEL, revision=REVISION, local_dir=path,
                      allow_patterns=["*.json", "*.txt", "model.safetensors"])
    (path / "candidate101-model.json").write_text(json.dumps({"model": MODEL, "revision": REVISION}))


@lru_cache(maxsize=1)
def model(revision):
    from sentence_transformers import SentenceTransformer

    instance = SentenceTransformer(str(model_path().resolve()), local_files_only=True, device="cpu")
    instance.max_seq_length = 256
    return instance


@lru_cache(maxsize=1024)
def embedding(revision, text):
    return model(revision).encode(text, normalize_embeddings=True)


def semantic_reason():
    bundle, reason = bundled_embeddings()
    return None if bundle or local_model_reason() is None else reason


def semantic_scores(query, texts):
    bundle, _ = bundled_embeddings()
    if bundle:
        _, vectors = bundle
        try:
            query_vector = vectors[text_id(query)]
            return [float(query_vector @ vectors[text_id(text)]) for text in texts]
        except KeyError:
            raise ValueError("A semantic trial used text absent from the validated fixture bundle.") from None
    reason = semantic_reason()
    if reason:
        raise RuntimeError(reason)
    query_vector = embedding(REVISION, query)
    return [float(query_vector @ embedding(REVISION, text)) for text in texts]


def local_settings():
    return dict(**model_configuration(), sentence_transformers=version("sentence-transformers"),
                torch=version("torch"))


def semantic_settings():
    bundle, _ = bundled_embeddings()
    if bundle:
        manifest, vectors = bundle
        return dict(**manifest["model"], source="precomputed", vector_count=len(vectors),
                    fixture_sha256=manifest["fixture_sha256"], vectors_sha256=manifest["vectors_sha256"])
    return dict(**local_settings(), source="local inference")

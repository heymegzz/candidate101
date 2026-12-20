"""Local semantic adapter. Model acquisition is an explicit CLI operation."""
from functools import lru_cache
from importlib.metadata import version
from importlib.util import find_spec
import json
import os
from pathlib import Path

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"


def model_path():
    return Path(os.getenv("C101_MODEL_DIR", ".candidate101/minilm"))


def semantic_reason():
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


def semantic_scores(query, texts):
    reason = semantic_reason()
    if reason:
        raise RuntimeError(reason)
    query_vector = embedding(REVISION, query)
    return [float(query_vector @ embedding(REVISION, text)) for text in texts]


def semantic_settings():
    return dict(id=MODEL, revision=REVISION, pooling="mean", max_tokens=256,
                normalization="L2", sentence_transformers=version("sentence-transformers"),
                torch=version("torch"))

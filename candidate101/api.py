from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Path as PathParam, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .benchmark import ROLES, VERSION, methods, pair_comparison, run
from .clarify import clarify
from .exports import csv_export
from .storage import database, load, save

Transformation = Literal["paraphrase", "reorder", "identical", "removal"]
RoleId = Literal["pilot", "search", "backend", "analytics"]
MethodId = Literal["tfidf", "evidence", "semantic", "llm"]


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: RoleId
    method: MethodId
    k: int = Field(strict=True, ge=1, le=11)


class ClarificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reply: Literal["owned", "teammate", "unsure"] | None = None


@lru_cache(maxsize=128)
def compute(role, method, k):
    return run(role, method, k)


def create_app(url=None):
    @asynccontextmanager
    async def lifespan(app):
        engine = database(url)
        app.state.engine = engine
        app.state.default = save(engine, compute("pilot", "tfidf", 3))
        yield

    app = FastAPI(title="Candidate #101", version=VERSION, lifespan=lifespan)

    @app.get("/api/health")
    def health():
        load(app.state.engine, app.state.default["id"])
        return dict(status="ok", version=VERSION)

    @app.get("/api/roles")
    def roles():
        return [dict(id=key, name=role["name"], query=role["query"], criteria=role["criteria"],
                     size=len(role["profiles"])) for key, role in ROLES.items()]

    @app.get("/api/methods")
    def available_methods():
        return methods()

    @app.get("/api/default")
    def default():
        return app.state.default

    @app.get("/api/compare")
    def compare(role: RoleId, k: Annotated[int, Query(ge=1, le=11)], kind: Transformation):
        if k >= len(ROLES[role]["profiles"]):
            raise HTTPException(422, "K must be smaller than the fixture pool.")
        enabled = [item for item in methods() if item["available"]]
        try:
            records = [compute(role, item["id"], k) for item in enabled]
        except (OSError, ValueError, RuntimeError):
            raise HTTPException(503, "A scoring method could not complete the comparison.") from None
        shared, summary = pair_comparison(records, kind)
        return dict(role=role, k=k, kind=kind, pair_ids=shared,
                    rows=[dict(method=item["id"], **summary[item["id"]],
                               all_valid=record["metrics"][kind]["valid"],
                               cutoff_ties=summary[item["id"]]["valid"]-summary[item["id"]]["untied"])
                          for item, record in zip(enabled, records)])

    @app.post("/api/runs")
    def create(request: RunRequest):
        if request.k >= len(ROLES[request.role]["profiles"]):
            raise HTTPException(422, "K must be smaller than the fixture pool.")
        method = next(item for item in methods() if item["id"] == request.method)
        if not method["available"]:
            raise HTTPException(422, method["reason"])
        try:
            record = compute(request.role, request.method, request.k)
        except (OSError, ValueError, RuntimeError):
            raise HTTPException(503, "The requested evaluator could not load or score the fixture.") from None
        return save(app.state.engine, record)

    def find(run_id):
        record = load(app.state.engine, run_id)
        if record is None:
            raise HTTPException(404, "Run not found.")
        return record

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str = PathParam(pattern=r"^[a-f0-9]{20}$")):
        return find(run_id)

    @app.get("/api/runs/{run_id}/export")
    def export(format: Literal["csv", "json"], run_id: str = PathParam(pattern=r"^[a-f0-9]{20}$")):
        import json

        record = find(run_id)
        content = csv_export(record) if format == "csv" else json.dumps(record, ensure_ascii=False, indent=2) + "\n"
        return Response(content, media_type="text/csv" if format == "csv" else "application/json",
                        headers={"Content-Disposition": f'attachment; filename="candidate101-{run_id}.{format}"'})

    @app.post("/api/clarify")
    def ask(request: ClarificationRequest):
        return clarify(request.reply)

    dist = Path(__file__).resolve().parents[1] / "web/dist"
    if dist.is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/", include_in_schema=False)
        def frontend():
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    return app


app = create_app()

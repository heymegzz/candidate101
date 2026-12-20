"""Recompute exported artifacts or explicitly configure optional evaluators."""
from argparse import ArgumentParser
import json
from pathlib import Path

from .benchmark import KINDS, ROLES, pair_comparison, run
from .exports import csv_export
from .optional import download, precompute, semantic_reason


def write_run(path, result):
    name = f"{result['role']}-{result['method']}-k{result['k']}"
    (path / f"{name}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    (path / f"{name}.csv").write_text(csv_export(result))


def shared_metrics(records):
    report = {}
    for role in sorted({r["role"] for r in records}):
        cases = [r for r in records if r["role"] == role]
        report[role] = {kind: pair_comparison(cases, kind)[1] for kind in KINDS}
    return report


def main():
    parser = ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    local = sub.add_parser("evaluate")
    local.add_argument("--out", type=Path, default=Path("results"))
    local.add_argument("--semantic", action="store_true")
    sub.add_parser("download-model")
    sub.add_parser("precompute-embeddings")
    llm = sub.add_parser("llm")
    llm.add_argument("--role", choices=ROLES, required=True)
    llm.add_argument("--k", type=int, default=3)
    llm.add_argument("--cap", type=int, choices=range(1, 101), metavar="1–100", required=True)
    llm.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "download-model":
        download()
        return
    if args.command == "precompute-embeddings":
        precompute()
        return
    args.out.mkdir(parents=True, exist_ok=True)
    if args.command == "llm":
        from .llm import Adapter

        if not 1 <= args.k < len(ROLES[args.role]["profiles"]):
            parser.error("K must be smaller than the fixture pool.")
        try:
            adapter = Adapter(args.cap)
            with adapter.client:
                role = ROLES[args.role]
                repeats = []
                for profile in role["profiles"]:
                    try:
                        first = adapter(profile["original"], role["criteria"], fresh=True)
                        second = adapter(profile["original"], role["criteria"], fresh=True)
                        repeats.append(dict(profile=profile["id"], first=first, second=second,
                                            changed=first != second, score_delta=second["lower"] - first["lower"]))
                    except (RuntimeError, ValueError) as exc:
                        repeats.append(dict(profile=profile["id"], error=str(exc)))
                (args.out / "unchanged-repeats.json").write_text(json.dumps(repeats, indent=2) + "\n")
                if any("error" in row for row in repeats):
                    parser.error("Repeat failures recorded. Wording comparison was skipped.")
                result = run(args.role, "llm", args.k, adapter, dict(model=adapter.model, repeats=repeats,
                                                                     cap=args.cap, timeout_seconds=20))
                write_run(args.out, result)
        except (RuntimeError, ValueError) as exc:
            parser.error(str(exc))
        return
    if args.semantic and semantic_reason():
        parser.error(semantic_reason())
    methods = ["tfidf", "evidence"] + (["semantic"] if args.semantic else [])
    records = [run(role, method, 3) for role in ROLES for method in methods]
    for result in records:
        write_run(args.out, result)
        print(result["role"], result["method"], result["id"], result["metrics"]["paraphrase"])
    (args.out / "shared-pairs.json").write_text(json.dumps(shared_metrics(records), indent=2) + "\n")


if __name__ == "__main__":
    main()

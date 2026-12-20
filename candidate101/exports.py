import csv
import io
import json


def csv_export(record):
    stream = io.StringIO(newline="")
    fields = ["provenance", "id", "role", "method", "k", "seed", "data_hash", "engine_hash",
              "version", "dependencies", "settings", "pair", "profile", "kind", "review",
              "status", "reason", "original", "variant", "flip", "rank_change", "entered", "exited",
              *[f"{phase}_{field}" for phase in ("before", "after") for field in
                ("score", "rank", "cutoff", "distance", "inside", "tie", "evidence")]]
    writer = csv.DictWriter(stream, fields)
    writer.writeheader()
    for row in record["rows"]:
        flat = {key: record[key] for key in fields if key in record}
        flat.update({key: row[key] for key in fields if key in row and key != "id"})
        flat["pair"] = row["id"]
        for phase in ("before", "after"):
            flat.update({f"{phase}_{key}": value for key, value in row.get(phase, {}).items()
                         if f"{phase}_{key}" in fields})
        writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value
                         for key, value in flat.items()})
    return stream.getvalue()

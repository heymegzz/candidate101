"""Rebuild the checked-in synthetic fixtures from their authored fact ledger."""
import ast
import json
from pathlib import Path
import random
import re

root = Path(__file__).resolve().parents[1]
dest = root / "candidate101/data/fixtures.json"

# Each row contains a criterion, weight, source-visible rule cues, a question,
# and paired renderings of independently authored evidence states.
definitions = {
    "search": ("Python search engineer", [
        ("Python API", .30, r"python", r"apis?|endpoints?", "Which Python endpoint did you build yourself?",
         ("I built a Python API.", "I created endpoints in Python."),
         ("I helped test a Python API.", "I assisted in testing endpoints in Python."),
         ("I did not build the Python API.", "I did not create the endpoints in Python.")),
        ("Semantic search", .30, r"semantic search|meaning-based lookup", r"search|lookup", "Which part of search did you implement yourself?",
         ("I implemented semantic search.", "I built meaning-based lookup."),
         ("I helped test semantic search.", "I assisted in testing meaning-based lookup."),
         ("I did not implement semantic search.", "I did not build meaning-based lookup.")),
        ("Retrieval recall", .25, r"recall|fraction of relevant items returned|share of relevant items returned", r"retrieval|recall|relevant items", "How did you measure retrieval recall?",
         ("I measured retrieval recall.", "I measured the fraction of relevant items returned."),
         ("I helped test retrieval recall.", "I assisted in testing the fraction of relevant items returned."),
         ("I did not measure retrieval recall.", "I did not measure the fraction of relevant items returned.")),
        ("SQL storage", .15, r"sql|postgresql", r"stor\w*|sav\w*|persist\w*|record\w*", "What did you store in SQL yourself?",
         ("I saved experiment results in SQL.", "I persisted experiment results using SQL."),
         ("I helped test SQL storage.", "I assisted in testing storage in SQL."),
         ("I did not save the results in SQL.", "I did not persist the results using SQL.")),
    ]),
    "backend": ("Backend intern", [
        ("HTTP API", .30, r"http", r"apis?|endpoints?", "Which HTTP endpoint did you implement?",
         ("I built an HTTP API.", "I created endpoints over HTTP."),
         ("I helped test an HTTP API.", "I assisted in testing endpoints over HTTP."),
         ("I did not build the HTTP API.", "I did not create the endpoints over HTTP.")),
        ("PostgreSQL storage", .25, r"postgresql", r"stor\w*|sav\w*|persist\w*|record\w*", "What did you store in PostgreSQL yourself?",
         ("I saved pickup events in PostgreSQL.", "I recorded pickup events using PostgreSQL."),
         ("I helped test PostgreSQL storage.", "I assisted in testing storage in PostgreSQL."),
         ("I did not save pickup events in PostgreSQL.", "I did not record pickup events using PostgreSQL.")),
        ("Integration tests", .25, r"integration", r"test\w*|check\w*", "Which integration tests did you write?",
         ("I wrote six integration tests.", "I created six integration checks."),
         ("I helped review six integration tests.", "I assisted in reviewing six integration checks."),
         ("I did not write the six integration tests.", "I did not create the six integration checks.")),
        ("Service deployment", .20, r"deploy\w*|releas\w*", r"service|staging", "Which service did you deploy, and where?",
         ("I deployed the service to staging.", "I released the service to the staging environment."),
         ("I helped test the deployed service.", "I assisted in testing the released service."),
         ("I did not deploy the service to staging.", "I did not release the service to the staging environment.")),
    ]),
    "analytics": ("Analytics intern", [
        ("SQL joins", .35, r"sql|quer\w*|joins?", r"joins?|quer\w*", "Which part of the database work did you implement yourself?",
         ("I wrote the SQL joins and verified the results.", "I created the joins in SQL and checked the results."),
         ("I helped review the SQL joins.", "I assisted in reviewing the joins in SQL."),
         ("A teammate wrote all queries.", "My teammate wrote every query.")),
        ("Data cleaning", .25, r"duplicat\w*|deduplicat\w*", r"rows|records", "Which records did you clean yourself?",
         ("I removed duplicate rows.", "I deduplicated the records."),
         ("I helped review duplicate rows.", "I assisted in reviewing duplicated records."),
         ("I did not remove duplicate rows.", "I did not deduplicate the records.")),
        ("Reporting", .25, r"dashboard|report", r"weekly", "What weekly report did you build?",
         ("I built a weekly dashboard.", "I created a dashboard for weekly reporting."),
         ("I helped review the weekly dashboard.", "I assisted in reviewing the dashboard for weekly reporting."),
         ("I did not build the weekly dashboard.", "I did not create the dashboard for weekly reporting.")),
        ("Validation checks", .15, r"validat\w*|sanity", r"check\w*", "What validation checks did you run?",
         ("I ran three validation checks.", "I performed three sanity checks."),
         ("I helped review three validation checks.", "I assisted in reviewing three sanity checks."),
         ("I did not run the three validation checks.", "I did not perform the three sanity checks.")),
    ]),
}
# Design coverage and give the pools multiple near-cutoff profiles. Profile
# identity is assigned by seeded shuffling before any evaluator is run.
patterns = ["SSSS", "SSPS", "SSSP", "PSSS", "SPSS", "SPSU", "USSS", "PSPU", "CUUP", "UPPC", "UUCP", "PUUC"]
actions = {
    "search": [r"built|build|created", r"implemented|built|build",
               r"measured|evaluated|tested|measure", r"saved|stored|persisted|recorded|persist|save|used"],
    "backend": [r"built|build|created|implemented", r"saved|recorded|stored|persisted",
                r"wrote|created", r"deployed|released"],
    "analytics": [r"wrote|created", r"removed|deduplicated", r"built|created", r"ran|performed"],
}
states = dict(S="supported", P="partial", C="contradicted", U="unknown")
rng = random.Random(101)
roles = {}
for slug, (name, definition) in definitions.items():
    criteria = [
        dict(id=f"c{i+1}", label=label, weight=weight, topic=topic, context=context, action=actions[slug][i], question=question)
        for i, (label, weight, topic, context, question, *_) in enumerate(definition)
    ]
    profiles = []
    sequence = rng.sample(patterns, len(patterns))
    for index, pattern in enumerate(sequence, 1):
        facts = []
        for rule, definition_row, state in zip(criteria, definition, pattern):
            if state != "U":
                original, rewrite = definition_row[5 + "SPC".index(state)]
                facts.append(dict(criterion=rule["id"], state=states[state], original=original, paraphrase=rewrite))
        originals = [fact["original"] for fact in facts]
        # Removal is chosen from the authored statements, never by inspecting a score.
        remove = next((i for i, fact in enumerate(facts) if fact["state"] == "supported"), None)
        profiles.append(dict(
            id=f"{slug[0].upper()}{index:02}",
            original=" ".join(originals), reorder=" ".join(reversed(originals)),
            paraphrase=" ".join(fact["paraphrase"] for fact in facts),
            removal=" ".join(s for i, s in enumerate(originals) if i != remove) if remove is not None else None,
            facts=facts, reference=None if "U" in pattern else pattern.count("S") >= 3 and "C" not in pattern,
            review="provisional",
        ))
    terms = {
        "search": "Build Python APIs for semantic search. Evaluate retrieval with recall. Store results in SQL.",
        "backend": "Build HTTP API endpoints. Save events in PostgreSQL. Write integration tests. Deploy the service to staging.",
        "analytics": "Write SQL joins. Remove duplicate rows. Build a weekly dashboard. Run validation checks.",
    }
    roles[slug] = dict(name=name, query=terms[slug], criteria=criteria, profiles=profiles)

tree = ast.parse((root / "reference/pilot.py").read_text())
values = {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
          if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in {"job", "rows"}}
# Exact sentence removals are a new control, outside the supplied pilot fit.
pilot_removed = {
    1: "Measured retrieval recall and stored results in SQL.",
    3: "Implemented semantic search in Java.",
    6: "Used SQL for storage.",
    7: "Tested retrieval recall on a search benchmark in Python.",
}
pilot = []
for index, (original, rewrite) in enumerate(values["rows"], 1):
    sentences = re.split(r"(?<=\.) ", original)
    removed = pilot_removed.get(index)
    pilot.append(dict(id=f"P{index}", original=original, paraphrase=rewrite,
                      reorder=" ".join(reversed(sentences)),
                      removal=" ".join(s for s in sentences if s != removed) if removed else None,
                      review="provisional", reference=None, facts=[]))
roles["pilot"] = dict(name="Python search engineer · pilot", query=values["job"],
                      criteria=roles["search"]["criteria"], profiles=pilot)
dest.write_text(json.dumps(roles, indent=2) + "\n")

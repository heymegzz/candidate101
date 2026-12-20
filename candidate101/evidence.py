"""Conservative evidence extraction from role criteria and source text only."""
import re

SENTENCE = re.compile(r"[^.!?]+[.!?]?")
OWNER_PREFIX = re.compile(r"^I ", re.I)
CONJUNCTION = re.compile(
    r" and (?=(?:stored|saved|persisted|recorded|measured|built|implemented|wrote|created)\b)", re.I
)
SQL_USE = re.compile(r"^Used SQL (?:for storage|to (?:persist|save|store|record))\b", re.I)
SHARED = re.compile(r"^I (?:helped|assisted|contributed)\b", re.I)
DENIED = re.compile(r"^(?:I (?:did not|never|didn't)\b|(?:A|My) teammate wrote (?:all|every)\b)", re.I)
EXPLANATIONS = {
    "supported": "The text states a personal action that matches the criterion.",
    "partial": "The text describes assistance. Independent ownership is unresolved.",
    "contradicted": "The text explicitly denies the action or assigns all of it to someone else.",
    "unknown": "No explicit statement establishes or denies the required action.",
}


def assess(text, criteria):
    sentences = [match.group().strip() for match in SENTENCE.finditer(text)]
    items = []
    for criterion in criteria:
        signals = {}
        for span in sentences:
            def matches(clause):
                return all(re.search(criterion[key], clause, re.I) for key in ("topic", "context"))

            clauses = CONJUNCTION.split(OWNER_PREFIX.sub("", span))
            action = rf"^(?:Used Python to )?(?:{criterion['action']})\b"
            if matches(span) and DENIED.search(span):
                signals.setdefault("contradicted", []).append(span)
            elif matches(span) and SHARED.search(span):
                signals.setdefault("partial", []).append(span)
            elif any(matches(clause) and re.search(action, clause, re.I)
                     and (not re.match(r"^used (?!python to )", clause, re.I) or SQL_USE.search(clause))
                     for clause in clauses):
                signals.setdefault("supported", []).append(span)
        status = next((s for s in ("contradicted", "supported", "partial") if s in signals), "unknown")
        conflict = "supported" in signals and "contradicted" in signals
        weight = criterion["weight"]
        lower = weight * {"supported": 1, "partial": .5, "unknown": 0, "contradicted": 0}[status]
        upper = weight if status == "unknown" or conflict else lower
        quotes = [span for span in sentences if any(span in group for group in signals.values())]
        items.append(dict(
            id=criterion["id"], label=criterion["label"], weight=weight,
            status=status, quotes=quotes, lower=lower, upper=upper,
            explanation=("Conflicting claims. The lower bound uses the denial pending review."
                         if conflict else EXPLANATIONS[status]),
        ))
    return dict(lower=sum(item["lower"] for item in items),
                upper=sum(item["upper"] for item in items),
                coverage=sum(item["weight"] for item in items if item["status"] != "unknown"),
                criteria=items)

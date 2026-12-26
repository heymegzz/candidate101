"""Conservative evidence extraction from role criteria and source text only."""
import re

SENTENCE = re.compile(r"[^.!?]+[.!?]?")
OWNER_PREFIX = re.compile(r"^I ", re.I)
CONJUNCTION = re.compile(
    r" and (?=(?:stored|saved|persisted|recorded|measured|built|implemented|wrote|created)\b)", re.I
)
SQL_USE = re.compile(r"^Used SQL (?:for storage|to (?:persist|save|store|record))\b", re.I)
SHARED = re.compile(r"^I (?:helped|assisted|contributed)\b", re.I)
CLAUSE = re.compile(r"\s*(?:;|,?\s+but\s+|,?\s+and\s+(?=I\b))\s*", re.I)
DENIED = re.compile(r"^(?:I )?(?:did not|never|didn't|didn’t)\b", re.I)
NEGATIVE_OBJECT = re.compile(r"\b(?:no|none of|zero|not a single)\b", re.I)
UNCLEAR = re.compile(r"\b(?:wrong|incorrect|broken|invalid|faulty|without|not|never|failed)\b", re.I)
# Only extend the SQL join vocabulary. Keep the authored fixture rules frozen.
JOIN_OBJECT = r"(?:(?:the|a|an|all|every|any|my|own|of|left|right|inner|outer|full|SQL|\d+)\s+)*joins?\b"
JOIN_CLAIM = re.compile(
    rf"^(?:wrote|created|implemented|built|was responsible for (?:writing|implementing|creating))\s+"
    rf"(?P<negative>no |zero |none of |not a single )?{JOIN_OBJECT}", re.I
)
TEAM_CLAIM = re.compile(
    rf"^(?:A|My) teammate (?:wrote|implemented|created|built) (?:all|every) (?:{JOIN_OBJECT}|(?:SQL )?quer(?:y|ies)\b)", re.I
)


def classify(clause, criterion):
    if SHARED.match(clause):
        return "partial"
    body = OWNER_PREFIX.sub("", clause)
    if criterion["label"] == "SQL joins":
        if DENIED.match(clause):
            denial = DENIED.sub("", clause).strip()
            if re.match(rf"^(?:write|wrote|implement|implemented|create|created|build|built) {JOIN_OBJECT}", denial, re.I):
                return "contradicted"
            return None
        if TEAM_CLAIM.match(clause):
            return "contradicted"
        claim = JOIN_CLAIM.match(body)
        if not claim:
            return None
        if claim["negative"]:
            return "contradicted"
    else:
        if DENIED.match(clause):
            return "contradicted"
        action = rf"^(?:Used Python to )?(?:{criterion['action']})\b"
        if not re.match(action, body, re.I):
            return None
        if re.match(r"^used (?!python to )", body, re.I) and not SQL_USE.match(body):
            return None
        if NEGATIVE_OBJECT.search(body):
            return "contradicted"
    return None if UNCLEAR.search(body) else "supported"


EXPLANATIONS = {
    "supported": "The text states a personal action that matches the criterion.",
    "partial": "The text describes assistance. Independent ownership is unresolved.",
    "contradicted": "The text explicitly denies the action or assigns all of it to someone else.",
    "unknown": "No explicit statement establishes or denies the required action.",
}


def assess(text, criteria):
    sentences = [match.group().strip() for match in SENTENCE.finditer(text)]
    clauses = [(span, clause) for span in sentences for part in CLAUSE.split(span)
               for clause in CONJUNCTION.split(part)]
    items = []
    for criterion in criteria:
        signals = {}
        for span, clause in clauses:
            if all(re.search(criterion[key], clause, re.I) for key in ("topic", "context")):
                signal = classify(clause, criterion)
                if signal:
                    signals.setdefault(signal, []).append(span)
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

"""A separate, fixed synthetic missing-evidence scenario."""
from .evidence import assess

REPLIES = {
    "owned": "I wrote the joins and verified the results.",
    "teammate": "A teammate wrote all queries.",
    "unsure": "I don't remember.",
}


def clarify(reply=None):
    from .benchmark import ROLES, comparison, position, rank

    role = ROLES["analytics"]
    criteria = role["criteria"]
    profile = next(p for p in role["profiles"] if [f["criterion"] for f in p["facts"]] == ["c2", "c3", "c4"]
                   and all(f["state"] == "supported" for f in p["facts"]))
    key = profile["id"]
    text = profile["original"]
    before = assess(text, criteria)
    baseline = {p["id"]: assess(p["original"], criteria)["lower"] for p in role["profiles"]}
    k = 3
    # Use the rival just inside/outside the boundary with the edited profile removed.
    rivals = {pid: value for pid, value in baseline.items() if pid != key}
    _, threshold, _ = position(rivals, k)

    def can_enter(item):
        if item["status"] != "unknown":
            return False
        best = baseline[key] + item["upper"]
        optimistic = {**baseline, key: best}
        return key not in rank(baseline)[:k] and key in rank(optimistic)[:k]

    unresolved = [item for item in before["criteria"] if can_enter(item)]
    chosen = max(unresolved, key=lambda item: item["weight"], default=None)
    if reply and not chosen:
        raise ValueError("No unresolved criterion could affect the cutoff.")
    appended = REPLIES.get(reply)
    after = assess(f"{text} {appended}" if appended else text, criteria)
    new_scores = dict(baseline, **{key: after["lower"]})
    return dict(profile=key, role=role["name"], k=k, original=text, replies=REPLIES if chosen else {},
                question=next(c["question"] for c in criteria if c["id"]==chosen["id"]) if chosen else None,
                reason=(f"{chosen['label']} could add up to {chosen['weight']:.2f}. The rival at K scores {threshold:.2f}."
                        if chosen else "No single unresolved criterion can change membership."),
                reply=appended, **comparison(key, baseline, new_scores, k, before, after))

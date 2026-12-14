from typing import Iterable, List


def string_match_all(preds: Iterable[str], refs: Iterable[Iterable[str]]) -> float:
    preds_list = list(preds)
    refs_list = [list(ref) for ref in refs]
    if not preds_list:
        return 0.0
    score = 0.0
    for pred, ref in zip(preds_list, refs_list):
        if not ref:
            continue
        score += sum(1.0 if item.lower() in pred.lower() else 0.0 for item in ref) / len(ref)
    return round(score / len(preds_list) * 100, 2)


def string_match_part(preds: Iterable[str], refs: Iterable[Iterable[str]]) -> float:
    preds_list = list(preds)
    refs_list = [list(ref) for ref in refs]
    if not preds_list:
        return 0.0
    score = 0.0
    for pred, ref in zip(preds_list, refs_list):
        if not ref:
            continue
        score += max(1.0 if item.lower() in pred.lower() else 0.0 for item in ref)
    return round(score / len(preds_list) * 100, 2)


def ruler_score(pred: str, answers: List[str], subset: str) -> float:
    if subset in {"qa_1", "qa_2"}:
        return string_match_part([pred], [answers])
    return string_match_all([pred], [answers])


def summarize_ruler(records: Iterable[dict], subset: str) -> dict:
    rows = list(records)
    ok_rows = [row for row in rows if row.get("status") == "ok"]
    preds = [str(row.get("pred", "")) for row in ok_rows]
    refs = [row.get("answers", []) for row in ok_rows]
    if subset in {"qa_1", "qa_2"}:
        return {
            "num_records": len(rows),
            "num_ok": len(ok_rows),
            "score_string_match_part": string_match_part(preds, refs),
        }
    return {
        "num_records": len(rows),
        "num_ok": len(ok_rows),
        "score_string_match_all": string_match_all(preds, refs),
    }

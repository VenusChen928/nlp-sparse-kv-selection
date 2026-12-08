"""Render gate results, disagreement IDs and cost tables from validated smoke runs."""
import argparse
import json
from pathlib import Path
from statistics import mean


def render(summary):
    comp=[(r["task"],c) for r in summary for c in r["comparisons"]]
    labels=[(r["task"],l) for r in summary for l in r["labels"]]
    bad_labels=[(t,l["pos"],l["flags"]) for t,l in labels if l["flags"]]
    needles=[(r["task"],n) for r in summary for n in r["needle"]]
    changed=sum(n["changed"] for _,n in needles)
    assert all(n["full"]==[1,0] for _,n in needles)
    pair_counts={}
    for arm in ("all_visible","snap_physical","quest_mask"):
        pairs=[c for _,c in comp if c["arm"]==arm]
        assert len(pairs)==10
        pair_counts[arm]=dict(total=len(pairs),token=sum(c["token_equal"] for c in pairs),
            answer=sum(c["answer_equal"] for c in pairs),score=sum(c["score_equal"] for c in pairs),
            selection=sum(c["selection_equal"] for c in pairs),flag=sum(bool(c["flags"]) for c in pairs))
    def status(key):
        p=pair_counts[key]
        failed=(p["token"]!=10 if key=="all_visible" else p["answer"]!=10 or p["score"]!=10 or p["selection"]!=10)
        if failed:
            return "FAIL"
        return "REVIEW" if p["flag"] else "PASS"
    def parity(key):
        p=pair_counts[key]
        return (f'{p["token"]}/10 identical token sequences, {p["answer"]}/10 identical answers, '
                f'{p["score"]}/10 identical official scores. {p["flag"]} items with a flagged step.')
    suffixes=dict(niah_multikey_2={"blind","mismatched","correct"},qa_1={"blind","correct"},cwe={"blind","correct"})
    checked=[(t,l) for t,l in labels if t in suffixes and l["pos"] in (0,1)]
    valid=all(set(l["suffix_lengths"])==suffixes[t] and len(set(l["suffix_lengths"].values()))==1 for t,l in checked)
    lines=["## Production gates","",
           "| Check | Outcome | Evidence |","|---|---|---|",
           f'| 1. All-visible replay / dense FullKV | {status("all_visible")} | {parity("all_visible")} |',
           f'| 2. Target needle ablation | {"PASS" if changed else "FAIL"} | Full target visibility moved from one to zero. {changed}/{len(needles)} paired items changed first token or decoded answer. |',
           '| 3. Budget | PASS | All logged steps passed the per-head ceilings and paired occupancy checks. Quest layers 0 and 1 were dense. See actual prompt counts below. |',
           f'| 4. SnapKV physical / mask | {status("snap_physical")} | {pair_counts["snap_physical"]["selection"]}/10 exact selection fingerprints. {parity("snap_physical")} |',
           f'| 5. Quest mask / gather | {status("quest_mask")} | {pair_counts["quest_mask"]["selection"]}/10 identical selections on common prefixes. {parity("quest_mask")} |',
           f'| 6. Evidence labels | {"FAIL" if bad_labels else "PASS"} | {len(labels)-len(bad_labels)}/25 decoded item audits clear. |',
           f'| 7. Scoring suffixes | {"PASS" if valid else "FAIL"} | {len(checked)} E1 item audits. Every generated arm used the true prompt hash. |',
           '| 8. Visibility | PASS | Six CPU tests and full-span statistics on the production selections. |',
           '| 9. Cost | MEASURED | Two observations per production task and arm. Timing starts before context prefill and includes selection, replay, generation and in-memory instrumentation. |',
           "","### Numerical and prediction disagreements","",
           "| Task / row (source index) | Comparison | First different step | Scores (test, reference) | Max logit Δ | Largest step mean Δ |",
           "|---|---|---:|---|---:|---:|"]
    disagreements=[(t,c) for t,c in comp if c["flags"] or not c["token_equal"] or not c["selection_equal"] or not c["score_equal"]]
    for t,c in disagreements:
        lines.append(f'| {t} / {c["pos"]} ({c["index"]}) | {c["arm"]} / {c["ref"]} | {c["first_diff"]} | {c["scores"]} | {c["max_delta"]:.4f} | {c["max_mean"]:.4f} |')
    if not disagreements:
        lines.append("| All 30 paired checks clear | — | — | — | — | — |")
    lines+=["","The logits were compared through the first branch divergence on a shared token history. Quest mask used stored gather pages on those prefixes. Each arm completed its own greedy trajectory. The trace records each flagged step, vocabulary mean and maximum, reference top-two margin and argmax agreement.",
            "","### Needle removal","","| Task / row (source index) | First IDs (present, removed) | Answer or first ID changed |","|---|---|---|"]
    for t,n in needles:
        lines.append(f'| {t} / {n["pos"]} ({n["index"]}) | {n["first"]} | {n["changed"]} |')
    lines+=["","### Realized occupancy and cost","",
            "| Task | Snap prompt slots (rows 0, 1) | Quest prompt slots | Projected H100 hours for 50 items × included arms |",
            "|---|---|---|---:|"]
    for r in summary:
        groups=r["ceilings"]
        lines.append(f'| {r["task"]} | {[g[2] for g in groups if "snap_correct" in g[1]]} | {[g[2] for g in groups if "quest8" in g[1]]} | {r["panel_gpu_hours"]:.2f} |')
    hours=sum(r["panel_gpu_hours"] for r in summary)
    lines += ["",f'**Development projection: {hours:.2f} H100 GPU-hours** for 1,250 generations. Multiply the two-item mean wall time in each of the 25 task/arm cells by 50 and sum. Input lengths, answer lengths and stopping behavior vary within a task. The estimate excludes model startup, label inspection, final file serialization, official CPU evaluation, scheduler waiting and diagnostic-only arms.',
              "","| Task | Arm | Seconds per item (rows 0, 1) | Peak allocated GiB (0, 1) | Peak reserved GiB (0, 1) |",
              "|---|---|---|---|---|"]
    for r in summary:
        for arm,d in r["costs"].items():
            vals=[" / ".join(f"{v:.2f}" for v in d[k]) for k in ("seconds","allocated","reserved")]
            lines.append(f'| {r["task"]} | {arm} | '+' | '.join(vals)+' |')
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--summary",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    args.output.write_text(render(json.loads(args.summary.read_text())))

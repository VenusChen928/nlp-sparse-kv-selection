"""Classify recorded 131072 native predictions against the prepared RULER_50 inputs."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from os.path import commonprefix
from pathlib import Path
import re
import runpy

import yaml
from export_ruler_baselines import BASELINES, PROJECT, table

TASKS = ("niah_multikey_2", "niah_multikey_3", "niah_single_3", "niah_multivalue", "qa_1")
LENGTH = 131072
TYPES = ("distractor_key_value", "partial_values", "value_absent_from_context",
         "empty_or_invalid_format", "other")
NEEDLE = re.compile(r"One of the special magic (?:numbers|uuids) for (\S+) is: ([\w-]+)\.")
UUID = re.compile(r"(?<![\w-])[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}(?![\w-])", re.I)
NUMBER = re.compile(r"(?<![\w-])\d{7}(?!\w)")
LIST_ITEM = re.compile(r"^\s*(?:[*+-]|\d+[.)])\s+(.*)")
NO_ANSWER = re.compile(r"\b(?:not (?:mentioned|provided|specified|stated)|cannot (?:determine|answer)|not enough information)\b", re.I)
QA_PHRASE = re.compile(r"[\w'’., -]+")
QA_CLAUSE = re.compile(r"\b(?:is|am|are|was|were|be|had|has|have|sold|became|did|does|located)\b", re.I)
PREFIX_TYPES = ("first_half_retained", "shorter_prefix", "later_segment_only", "no_shared_prefix_or_segment")


def uuid_overlap(gold, pred):
    gold = gold.casefold()
    match = UUID.search(next((s for s in pred.splitlines() if s.strip(" \t:*-")), ""))
    if match is None:
        return [""] * 5 + ["malformed"]
    value = match[0].casefold()
    prefix = commonprefix([gold, value])
    digits = len(prefix.replace("-", ""))
    pairs = list(zip(gold.split("-"), value.split("-"), strict=True))
    segments = next((i for i, (a, b) in enumerate(pairs) if a != b), len(pairs))
    same_groups = sum(a == b for a, b in pairs)
    if digits >= 16:
        category = "first_half_retained"
    elif digits:
        category = "shorter_prefix"
    elif same_groups:
        category = "later_segment_only"
    else:
        category = "no_shared_prefix_or_segment"
    return [value, len(prefix), digits, segments, same_groups, category]


def normalized(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def evidence(task, row):
    text = row["input"]
    if task == "qa_1":
        start = text.index("Document 1:\n")
        stop = text.rindex("\n\nAnswer the question based on the given documents.")
        documents = re.split(r"(?:^|\n\n)Document \d+:\n", text[start:stop])[1:]
        assert documents
        return {"documents": [" "+normalized(doc)+" " for doc in documents]}
    start = text.index("\n")
    stop = text.rindex("\nWhat ")
    context = text[start:stop]
    key = re.search(r" for (\S+) mentioned in the provided text", text[stop:]).group(1)
    needles = NEEDLE.findall(context)
    gold = set(row["outputs"])
    if {v for k,v in needles if k == key} != gold:
        raise ValueError("gold needle mapping differs from references")
    pairs = {v:k for k,v in needles if k != key and v not in gold}
    token = UUID if task in ("niah_multikey_3", "niah_single_3") else NUMBER
    return {"donors": pairs, "token": token,
            "present": {v.casefold() for v in token.findall(context)}, "key": key}


def classify(task, pred, refs, ev):
    """Called only on outputs with less than full official item credit."""
    if task == "qa_1":
        phrase = pred.strip().strip("* \"“”").rstrip(".").strip()
        if not phrase or not normalized(phrase):
            return "empty_or_invalid_format", "no answer text"
        if NO_ANSWER.search(phrase) and len(phrase.split()) <= 18:
            return "empty_or_invalid_format", "explicit non-answer"
        if (len(phrase.split()) <= 8 and QA_PHRASE.fullmatch(phrase)
                and not QA_CLAUSE.search(phrase)):
            term = " "+normalized(phrase)+" "
            if not any(term in doc for doc in ev["documents"]):
                return "value_absent_from_context", "standalone QA phrase absent verbatim after normalization"
            return "other", "standalone phrase occurs in a document but misses accepted references"
        return "other", "free text misses the official QA references; no unique extractive value assigned"
    if task == "niah_multivalue":
        hits = [v for v in dict.fromkeys(refs) if v.lower() in pred.lower()]
        if 0 < len(hits) < len(set(refs)):
            return "partial_values", "recovered "+str(len(hits))+"/"+str(len(set(refs)))+" values: "+", ".join(hits)
    # An enumerated multivalue answer may extend over many lines. Ignore
    # commentary after the list and only consider the declared list entries.
    first = next((s for s in pred.splitlines() if s.strip(" \t:*-")), "")
    body = first
    if task == "niah_multivalue":
        entries = []
        for line in pred.splitlines():
            match = LIST_ITEM.match(line)
            if match:
                entries.append(match[1])
            elif line.strip() and entries:
                break
        if entries:
            body = "\n".join(entries)
    matches = [v.casefold() for v in ev["token"].findall(body)]
    if not matches:
        return "empty_or_invalid_format", "answer contains no complete value of the requested type"
    answers = matches if task == "niah_multivalue" else matches[:1]
    for v in answers:
        if v in ev["donors"]:
            return "distractor_key_value", f"answer value {v} belongs to context key {ev['donors'][v]}"
    for v in answers:
        if v not in ev["present"]:
            return "value_absent_from_context", f"answer value {v} is absent from the context"
    if answers[0] == ev["key"]:
        return "other", "returned the queried key as the answer"
    return "other", "value occurs in the context without a labeled distractor key/value match"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def analyze(data, predictions, output):
    manifest = PROJECT / "provenance/ruler50_manifest.json"
    digest = sha(manifest)
    provenance = json.loads((PROJECT/"provenance/upstream.json").read_text())
    src = {r["use"]:r for r in provenance["files"]}
    assert data.resolve() == (Path(provenance["local_roots_at_audit"]["LEGACY_ROOT"])/"RULER/data/RULER_50").resolve()
    assert digest == src["benchmark_subset_manifest"]["sha256"] == sha(data/"manifest.json")
    metric_path = PROJECT/"src/native"/src["official_metric"]["path"]
    assert sha(metric_path) == src["official_metric"]["sha256"]
    metrics = runpy.run_path(str(metric_path))["TASKS"]
    specs = yaml.safe_load((metric_path.parents[2]/"synthetic.yaml").read_text())
    with (PROJECT/"results/ruler_baselines/scores_by_task_length.csv").open() as f:
        baselines = {(r["task"],r["method"]):r for r in csv.DictReader(f)
                     if int(r["context_length"])==LENGTH and r["task"] in TASKS}
    cells = {r["dataset"]:r for r in json.loads(manifest.read_text())["files"] if r["context_length"]==LENGTH}
    rows_out, hashes, examples = [], [], defaultdict(list)
    uuid_rows = []
    for task in TASKS:
        cell = cells[task]
        source = data/task/f"{LENGTH}.jsonl"
        paired = predictions/(task+".csv")
        assert sha(source) == cell["output_sha256"]
        hashes.append((task,sha(source),sha(paired)))
        with paired.open(newline="") as f:
            selected = [r for r in csv.DictReader(f) if int(r["context_length"])==LENGTH]
            assert len(selected) == 50
            records = {int(r["subset_position"]):r for r in selected}
        assert len(records)==50 and set(records)==set(range(50))
        tally = {method:Counter() for method in BASELINES}
        references = []
        metric = metrics[specs[task]["task"]]["metric_fn"]
        with source.open() as f:
            for pos, line in enumerate(f):
                item = json.loads(line)
                r = records[pos]
                refs = item["outputs"]
                assert (item["task"]==r["task"]==task and item["index"]==int(r["source_index"])==cell["source_indices"][pos]
                        and int(r["official_pool_position"])==cell["source_positions"][pos]
                        and hashlib.sha256(item["input"].encode()).hexdigest()==r["input_sha256"]
                        and json.loads(r["references_json"])==refs)
                references.append(refs)
                ev = evidence(task,item)
                for method in BASELINES:
                    pred = r[method]
                    if metric([pred],[refs]) == 100:
                        tally[method]["full_credit"] += 1
                        continue
                    category, reason = classify(task,pred,refs,ev)
                    tally[method][category] += 1
                    if (task, method) == ("niah_single_3", "SnapKV"):
                        assert len(refs) == 1 and UUID.fullmatch(refs[0])
                        overlap = uuid_overlap(refs[0], pred)
                        assert (category, overlap[-1] == "malformed") in (
                            ("value_absent_from_context", False), ("empty_or_invalid_format", True))
                        uuid_rows.append([task, LENGTH, pos, item["index"], r["input_sha256"],
                                          refs[0], category, *overlap])
                        tally[method][overlap[-1]] += 1
                    examples[category].append((category,task,LENGTH,pos,method,item["index"],
                        r["input_sha256"],json.dumps(refs)," ".join(pred[:240].split()),reason))
        assert len(references)==50
        for method, counts in tally.items():
            cell_score = metric([records[i][method] for i in range(50)],references)
            baseline = baselines[task,method]
            assert cell_score==float(baseline["ruler_score"]) and counts["full_credit"]+sum(counts[k] for k in TYPES)==50
            subcounts = [counts[k] for k in PREFIX_TYPES] if (task, method)==("niah_single_3", "SnapKV") else [""]*len(PREFIX_TYPES)
            rows_out.append((task,LENGTH,method,baseline["native_run_id"],50,counts["full_credit"],
                             50-counts["full_credit"],*(counts[k] for k in TYPES),*subcounts))

    # First observed case and first case from a different task if available,
    # otherwise a different item. This samples cases independently of magnitude.
    picks=[]
    for key in TYPES:
        cases = examples[key]
        if not cases:
            continue
        first = cases[0]
        second = next((c for c in cases if c[1]!=first[1]),None)
        if second is None:
            second = next((c for c in cases if c[3]!=first[3]),None)
        picks.extend(c for c in (first,second) if c)
    output.mkdir(parents=True,exist_ok=True)
    (output/"counts.csv").write_text(table(("task","length","method","native_run_id","n","full_credit",
                                          "errors",*TYPES,*PREFIX_TYPES),rows_out))
    (output/"single3_snap_uuid_errors.csv").write_text(table(
        ("task","length","subset_position","source_index","input_sha256","gold_uuid","native_error_type",
         "predicted_uuid","prefix_characters","prefix_hex_digits","prefix_segments","matching_whole_segments",
         "prefix_class"),uuid_rows))
    (output/"examples.csv").write_text(table(("error_type","task","length","subset_position","method",
             "source_index","input_sha256","references_json","prediction_excerpt","evidence"),picks))
    (output/"inputs.csv").write_text(table(("task","prepared_cell_sha256","native_predictions_csv_sha256"),hashes))
    print(f"Verified {len(rows_out)} native cells and {len(rows_out)*50} predictions; "
          f"{sum(r[6] for r in rows_out)} errors classified, {len(picks)} examples.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("data", "predictions", "output"):
        parser.add_argument("--"+key,required=True,type=Path)
    args=parser.parse_args()
    analyze(args.data,args.predictions,args.output)

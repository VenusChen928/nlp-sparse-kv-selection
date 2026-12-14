"""Write the authors' handoff from the verified worktree, table diff and CPU build logs."""
import argparse
import subprocess
import zipfile
from pathlib import Path

from report_inputs import csvread
from report_v16_sources import dumpjson, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("repo", "checks", "out", "provenance"):
        parser.add_argument("--"+arg, type=Path, required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--revision", required=True)
    a = parser.parse_args()
    root = a.repo.resolve()
    result = Path("results/posthoc/report-v16")
    binding = result/"bindings"
    def git(*cmd):
        return subprocess.check_output(["git","-C",str(root),*cmd],text=True).strip()
    commit = git("rev-parse",a.revision)
    base = git("rev-parse",a.base)
    changes = git("diff","--name-status","--no-renames",base,commit).splitlines()
    for p in (a.provenance, a.out):
        changes.append("A\t"+str(p.resolve().relative_to(root)))
    observations = csvread(root/binding/"observations.csv")
    summaries = csvread(root/result/"paired.csv")
    # The archive is the authoritative inventory for clean uploads.
    with zipfile.ZipFile(root/"paper/overleaf.zip") as archive:
        assets = sorted(s for s in archive.namelist() if s.startswith(("figures/","tables/")))
        for s in assets:
            assert archive.read(s) == (root/"paper/build"/s).read_bytes(),s
    make = (a.checks/"make-check.log").read_text().strip()
    values = (a.checks/"check-values.log").read_text().strip()
    diff = (a.checks/"table-diff.log").read_text().strip()
    assert "0 changes across all tables." in diff and "114 Figure 1 source rows verified." in values
    outputs = {}
    for asset in assets:
        stem = Path(asset).stem.split("_cont")[0]
        is_table = asset.startswith("tables/")
        src = ["paper/tables/make_tables.py"] if is_table else ["paper/figures/make_figs.py","paper/figures/style.py"]
        if not stem.endswith("_legend"):
            src += ["paper/build/"+str(Path(asset).parent/(stem+".values.csv")), "report/numbers.csv"]
        if asset.startswith("figures/fig_native_") and not stem.endswith("_legend"):
            src += [str(binding/"figure-sources.csv"),"paper/panel_values.py","paper/prepare_values.py"]
        path = "paper/build/"+asset
        outputs[path] = dict(sources=src,sha256=sha(root/path))
        png = Path(path).with_suffix(".png")
        if (root/png).is_file():
            outputs[str(png)] = dict(sources=src if not is_table else [
                "paper/render_table_pngs.py", "paper/overleaf/main.tex", *["paper/build/"+s for s in assets if s.startswith("tables/"+stem)
                                              and (s=="tables/"+stem+".tex" or s.startswith("tables/"+stem+"_cont"))]],
                sha256=sha(root/png))
    fig1 = ["paper/build/figures/fig_native_"+s+".pdf" for s in ("length","heatmap","legend")]
    path = "paper/build/previews/fig_native.png"
    outputs[path] = dict(sources=["paper/figure_blocks.tex","paper/preview_v2.tex",*fig1],sha256=sha(root/path))
    for job, src in (("preview_v2", ["paper/preview_v2.tex", "paper/figure_blocks.tex"]),
                     ("preview", ["paper/preview.tex", "paper/overleaf/main.tex", "paper/figure_blocks.tex"])):
        files = ["paper/build/"+s for s in assets if job=="preview" or s.startswith("figures/")]
        path = "paper/"+job+".pdf"
        outputs[path] = dict(sources=[*src, *files, "paper/overleaf/neurips_2026.sty"],sha256=sha(root/path))
    outputs["paper/overleaf.zip"] = dict(sha256=sha(root/"paper/overleaf.zip"),
        sources=["paper/build/"+s for s in assets]+["paper/figure_blocks.tex",
        *["paper/overleaf/"+s for s in ("main.tex","macros.tex","references.bib","neurips_2026.sty","README.md")]])
    a.provenance.parent.mkdir(parents=True, exist_ok=True)
    dumpjson(a.provenance,dict(commit=commit,base=base,seed=None,
             operation="Deterministic rendering from archived scores and previously bound intervals",
             outputs=outputs))
    lines = ["# Report v16 exhibit and number checks", "",
             f"Exhibit, analysis and ledger revision `{commit}` on `report-v16`. "
             f"The figures branch at `{base}` is the comparison base. The subsequent handoff commit adds this file and the exhibit provenance manifest.",
             "", "## Figure 1", "",
             "The six baseline configurations appear in the same order in both panels. "
             "The frozen figure registry supplies all 36 macro-averages and 24 heatmap cells. "
             "The supplemental registry binds the remaining 54 heatmap cells to their existing F1 ledger IDs, "
             "including seven Quest-8 cells. [Source CSV and line for every point and cell](../"+str(binding/"figure-sources.csv")+")",
             "", "![Configuration legend](../paper/build/figures/fig_native_legend.png)", "",
             "![Macro-average by length](../paper/build/figures/fig_native_length.png)", "",
             "![Scores at 128K](../paper/build/figures/fig_native_heatmap.png)", "",
             "## Paired development analyses", "",
             "On QA-1, `snap_g_random` forces the opening prefix and combines the gold document with random context. "
             "`snap_g_only` retains gold, prefix and the final protected tokens. Both use the matched FullKV reference "
             "`dev-matched-20261209a-qa_1-all_visible`. On multivalue the left condition is frozen Quest-8 and the right condition is SnapKV.", "",
             "Both analyses are exploratory and outside the registered five-test Holm family. Each pair uses the same 50 items at 128K. "
             "Official scores were joined to the retained source IDs, input hashes and prompt hashes. "
             "Differences and wins follow the left-minus-right ordering. The intervals resample items within pairs "
             "10,000 times using NumPy PCG64 with seed 42 and the 2.5th and 97.5th percentiles. "
             "Binary comparisons use the exact two-sided McNemar test. Multivalue uses 10,000 two-sided paired sign flips "
             "with seed 42, including ties in the sampling array and applying the plus-one correction. "
             "[Paired item IDs, hashes, run IDs and scores](../"+str(result/"paired-items.csv")+")",
             "", "| Task | Left | Right | Left score | Right score | Higher / lower / equal | Difference [95% CI] | Raw p |",
             "|---|---|---|---:|---:|---:|---:|---:|"]
    for r in summaries:
        lines.append(f"| {r['task']} | {r['left']} | {r['right']} | {r['left_mean']} | {r['right_mean']} | "
                     f"{r['wins']}/{r['losses']}/{r['ties']} | {r['delta_points']} [{r['ci95_low']}, {r['ci95_high']}] | {r['raw_p']} |")
    lines += ["", "## Baseline logging and replay budget", "",
              "The six historical baseline runs contain no retained evidence-visibility measurements per head or decode step. "
              "The inventory covers all 23,400 raw case records across the six lengths, the prediction directories and their sidecars. "
              "The per-case logs include answers, predictions, scores, status, lengths, latency, memory and method-specific cache diagnostics. "
              "Examples include Random KV Drop’s dropped-window preview and Quest’s selected page count at prompt length. "
              "The official exports contain per-task predictions and references, submissions, score summaries and export manifests. "
              "[Source fields and files by run](../"+str(result/"baseline-inventory.json")+")", "",
              "The repository baseline tables contain 468 task-by-method-by-length scores and 36 equally weighted task averages. "
              "Each of the 13 task prediction CSVs includes the context length, subset and pool positions, source ID, input hash, "
              "references and six official postprocessed predictions. The separate failure-analysis files contain classified answer counts and examples. "
              "The development budget values below come from the recorded mechanism summary. Confirmation values pool sparse steps from "
              "all three 50-item shards per page size. [Confirmation input runs](../"+str(result/"confirmation-budget.csv")+")", "",
              "## Number audit", "",
              "CSV lines count the header as line 1. JSON array indices start at zero. Baseline macro-averages use 650 item scores "
              "across 13 tasks per length. For the maximum difference, n counts the six matched lengths. For the visibility inventory, n counts runs. "
              "A flagged difference uses the unrounded source value. [Row-level audit CSV](../"+str(binding/"observations.csv")+")", "",
              "| Meaning | Value | n | Split | Protocol | Source file and row | Ledger ID | Expected / check |",
              "|---|---:|---:|---|---|---|---|---|"]
    for r in observations:
        flag = ("**DIFFERS**" if r["check"]=="DIFFERS" else r["check"])
        status = (r["expected"]+" / "+flag) if r["expected"] else "—"
        src = r["source_file"]
        lines.append(f"| {r['meaning']} | {r['value']} | {r['n']} | {r['split']} | {r['protocol']} | "
                     f"[`{src}`](../{src}), {r['source_row']} | `{r['ledger_id']}` | {status} |")
    lines += ["", "The exact maximum is 4.1900 points at 4,096 tokens, which rounds to the draft’s 4.2 points.", "",
              "## CPU checks", "", "### check_values.py", "", "```text", values, "```", "",
              "### make check", "", "```text", make, "```", "",
              "### Table numeric-token comparison", "",
              "The comparison uses every generated tabular fragment. It normalizes the two Quest spellings, treats RQ identifiers as labels, "
              "and excludes the two new prose group rows with their LaTeX span arguments. All table value ledgers are also compared byte for byte.", "",
              "```text", diff, "```", "",
              "## Overleaf assets", "",
              "Upload [paper/overleaf.zip](../paper/overleaf.zip) for the full package. For a manual update, copy "
              "[main.tex](../paper/overleaf/main.tex) and [figure_blocks.tex](../paper/figure_blocks.tex) with the exhibits below. "
              "The experiments table is Table 2 and the registered comparisons are Table 3. The appendix tables retain their existing labels "
              "and method-block orientation. [Exhibit inputs and hashes](../"+str(a.provenance.resolve().relative_to(root))+")", "",
              "| Repository path | Upload path |", "|---|---|"]
    for s in assets:
        lines.append(f"| [`paper/build/{s}`](../paper/build/{s}) | `{s}` |")
    lines += ["", "## New and changed files", "", "```text", *sorted(changes,key=lambda s:s.split("\t")[-1]), "```"]
    a.out.write_text("\n".join(lines)+"\n")


if __name__=="__main__":
    main()

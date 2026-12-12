"""Native task summaries, resource accounting and appendix sheets."""
import json
import runpy

import numpy as np
import yaml

from report_inputs import ROOT, DEV, CONF, REPLAY, NATIVE, MK, CORRECTION, csvread, digest
from report_book import result,rel
from report_panels import task,label,both

NATIVE_METHODS=["FullKV","Random KV Drop","StreamingLLM postprefill","SnapKV","Quest p8","Quest p16"]


def family_tables(b):
    meta=json.loads((ROOT/"provenance/upstream.json").read_bytes())
    metricpath=next(x for x in meta["files"] if x["use"]=="official_metric")
    constants=ROOT/"src/native"/metricpath["path"]
    assert digest(constants)==metricpath["sha256"]
    metrics=runpy.run_path(str(constants))["TASKS"]
    specs=yaml.safe_load((constants.parents[2]/"synthetic.yaml").read_text())
    means={(r["task"],int(r["context_length"]),r["method"]):float(r["ruler_score"])
           for r in result("ruler_baselines/scores_by_task_length.csv")}
    for length in (65536,131072):
        rows=[]
        for t in sorted({t for t,l,m in means if t.startswith("niah")}):
            src=rel("ruler_baselines/predictions/"+t+".csv")
            rr=[r for r in csvread(ROOT/src) if int(r["context_length"])==length]
            assert len(rr)==50
            refs=[json.loads(r["references_json"]) for r in rr]
            partial=any(len(x)>1 for x in refs)
            fn=metrics[specs[t]["task"]]["metric_fn"]
            scored={m:np.array([fn([r[m]],[ref]) for r,ref in zip(rr,refs)]) for m in NATIVE_METHODS}
            for m in NATIVE_METHODS[1:]:
                base,arm=scored["FullKV"],scored[m]
                assert abs(arm.mean()-means[t,length,m])<0.012
                d=arm-base
                vals=[task(t),m,means[t,length,"FullKV"],means[t,length,m],"" if partial else int(sum(d<0)),
                      int(sum(d>0)) if partial else "",int(sum(d<0)) if partial else "",
                      int(sum(d==0)) if partial else "",float(np.mean(d)),"—"]
                rows.append((vals,50,DEV,NATIVE,both(src,rel("ruler_baselines/scores_by_task_length.csv"))))
        cols=["Task","Method","FullKV","Method score","Sparse-only wrong","Higher","Lower","Tied","Mean Δ","Oracle"]
        b.table(f"T-family-NIAH-{length//1024}K","NIAH retrieval   /   paired with native FullKV",
            f"RULER_50  /  Native access  /  {length//1024}K  /  n = 50 per task",cols,rows,
            "Single-reference tasks use sparse-only errors. Multi-reference tasks use higher/lower/tied official item scores. Δ = method minus FullKV. The historical oracle panel covers QA and CWE.")
        src=rel("gold_evidence/paired-audit/paired-counts.csv")
        rows=[]
        for r in csvread(ROOT/src):
            if int(r["length"])!=length: continue
            def parse(k): return int(r[k]) if r[k] else ""
            oracle=r["method"].startswith("gold_")
            cells=[r["task"],r["method"].replace("_"," "),r["reference"],float(r["reference_mean"]),float(r["mean_score"]),
                   parse("method_only_wrong"),parse("higher"),parse("lower"),parse("equal"),float(r["mean_difference"])]
            rows.append((cells,50,DEV,r["protocol"],src))
        b.table(f"T-family-QA-CWE-{length//1024}K","QA and word extraction   /   paired with FullKV",
            f"RULER_50  /  {length//1024}K  /  n = 50 per task  /  Direct reference protocol shown",
            ["Task","Method or oracle","FullKV protocol","FullKV","Method score","Method-only wrong","Higher","Lower","Tied","Mean Δ"],
            rows,"QA uses binary official scores. CWE and FWE use partial scores. Oracle rows use annotated masks or cropped evidence and have no sparse budget. The 128K CWE oracle comparison is solely against unrestricted FullKV. FWE has no historical oracle.")


def resources(b):
    cfgdir=ROOT/"provenance/native_configs"
    cfgpath=next(cfgdir.glob("*fullkv*"))
    cfg=json.loads(cfgpath.read_text().splitlines()[0]); L,H,K,D=[cfg[k] for k in ("num_layers","num_attention_heads","num_key_value_heads","head_dim")]
    T=131072; B=2048; M=1920
    def kv(width,heads): return 2*L*width*heads*D*2/2**30
    def ids(width,layers): return width*layers*H*8/2**20
    src=str(cfgpath.relative_to(ROOT)); aud="docs/KV_SELECTION_AUDIT.md"
    nominal="Nominal 128K geometry"; rows=[]
    def add(a,proto,capacity,visible,dense,meta,selection,freq,src2):
        rows.append(([a,proto,capacity,visible,dense,meta,selection,freq],1,nominal,proto,both(src,aud,src2)))
    qual="E0 diagnostic"
    add("FullKV",NATIVE,kv(T,K),"T + g",L,0,0,"Dense","src/native/fullkv/README.md" if (ROOT/"src/native/fullkv/README.md").exists() else aud)
    add("Random KV Drop",NATIVE,kv(B,K),"B + g",0,0,0,"Once; compact GQA","src/native/kvdrop/common/kvdrop_utils.py")
    add("StreamingLLM",NATIVE,kv(B,K),"≤ B",0,0,0,"Rolling sink + recent","src/native/streamingLLM/common/generation.py")
    add("SnapKV",NATIVE,kv(B,H),"B + g",0,0,ids(B-32,L),"Once; expanded heads","src/native/snapkv/common/qwen3_snapkv.py")
    for p in (8,16):
        meta=2*(L-2)*K*D*2*(T//p)/2**30
        add(f"Quest p{p}",NATIVE,kv(T,K),"≤ B on sparse layers",2,meta,ids(B//p,L-2),"Per step; gather","src/native/quest/common/qwen3_quest.py")
    add("All-visible",REPLAY,kv(T,K),"T + g",L,0,0,"Dense","src/kv_selection/replay.py")
    for arm in ["Correct / Original","Blind","Mismatched","Value Gold / repeat","Matched Random","Document Gold / Random",
                "Whole-needle Gold","Gold + Random context","Gold + Snap + prefix","Correct + prefix",
                "Correct, layers 0–1 dense"]:
        add(arm,REPLAY,kv(T,K),"M + g",2 if "dense" in arm else 0,0,ids(M,L),"Once; static mask","src/kv_selection/replay.py")
    for t in ("qa_1",MK):
        geometry=json.loads((ROOT/"results/posthoc/x2-geometry.json").read_bytes())[t]
        counts=[r["fixed_count"] for r in geometry]
        for key,width in (("min",min(counts)),("max",max(counts))):
            add("Gold only / "+task(t)+" "+key,REPLAY,kv(T,K),f"{width} + g",0,0,ids(width,L),
                "Once; annotated mask",rel("posthoc/x2-geometry.json"))
    for p,freq in [(8,"Per step"),(8,"Once; frozen"),(16,"Per step")]:
        hist=T-16
        meta=2*(L-2)*K*D*2*(hist//p)/2**30
        add(f"Quest p{p} "+("Frozen" if "Once" in freq else "Dynamic"),REPLAY,kv(T,K),"M − underfill + g",2,meta,
            ids((M-16)//p,L-2),freq,"src/kv_selection/replay.py")
    add("Physical Snap",qual,kv(M,H),"M + g",0,0,ids(M,L),"Once; compact expanded","src/kv_selection/replay.py")
    add("Quest p8 gather",qual,kv(T,K),"M − underfill + g",2,2*(L-2)*K*D*2*((T-16)//8)/2**30,
        ids((M-16)//8,L-2),"Per step; gather","src/kv_selection/replay.py")
    add("Dense reference",qual,kv(T,K),"T + g",L,0,0,"Dense","src/kv_selection/replay.py")
    add("Needle present / removed","E0 smoke",kv(T,K),"M + g",0,0,ids(M,L),"Once; static mask","src/kv_selection/replay.py")
    oracle="src/native/context_routing/oracle_ceiling/"
    add("Gold in-place","Oracle",kv(T,K),"V + g",0,0,0,"Shared static bias",oracle+"gold_inplace_mask/generation.py")
    add("Gold token reprefill","Oracle","18 × V/T","V + g",L,0,0,"Once; dense on reduced prompt",oracle+"gold_token_reprefill/generation.py")
    add("Gold answer only","Oracle","18 × R/T","R + g",L,0,0,"Once; rebuild and retokenize",oracle+"gold_answer_only/generation.py")
    b.table("T1-resources","T1   /   KV storage and logical access","Batch 1  /  BF16  /  Nominal prompt T = 131,072  /  B = 2,048  /  M = 1,920",
        ["Method or arm","Protocol","Prompt KV GiB","Visible / head / step","Dense layers","Extrema GiB","ID MiB¹","Frequency"],rows,
        "g = generated positions at the step. V = oracle-selected tokens, R = rebuilt prompt length. ¹One retained selector tensor or page list. In-place oracle also holds a shared BF16 bias (0.25 MiB at nominal T). Excludes score/mask/gather workspaces and duplicate logging tensors. Dense layers see their whole causal cache. Logical accounting only.")
    modelrows=[]
    for k,v in [("Prompt positions",T),("Native quota",B),("Replay prompt quota",M),("Decoder layers",L),
                ("Oracle shared BF16 bias MiB",2*T/2**20),
                ("Query heads",H),("GQA KV heads",K),("Head dimension",D),("BF16 bytes/element",2),
                ("Replay generated reserve",128),("Protected Snap tail",32)]:
        modelrows.append(([k,v],1,nominal,"geometry",both(src,"experiments/ALIGNMENT.md")))
    b.table("T1-geometry","T1   /   Resource formula inputs","Nominal geometry  /  KV = 2 × layers × positions × stored heads × head dimension × bytes",
            ["Geometry","Value"],modelrows,"GiB uses 2³⁰ bytes and MiB uses 2²⁰ bytes. Native Snap stores expanded query heads after compression. Full-length GQA stores KV heads.")


def appendices(b,inp,audit):
    src=rel("matched_development/native-replay.csv")
    rr=[([task(r["task"]),r["native_method"],r["replay_arm"],int(r["n"]),float(r["native_score"]),float(r["replay_score"]),
          float(r["replay_minus_native"]),int(r["improved"]),int(r["declined"]),int(r["tied"])],50,DEV,"native vs matched replay",src) for r in csvread(ROOT/src)]
    b.table("T-anchors","Native versus matched replay","RULER_50 development  /  128K  /  paired item scoring",
            ["Task","Native method","Replay arm","n","Native","Replay","Δ","Higher","Lower","Tied"],rr)
    b.table("T2-skeleton","T2   /   Elements and evidence","Author worksheet",
            ["Element","Supporting evidence (experiment and numbers)","Scope and limitations"],
            [([k,"",""],"",DEV,REPLAY,"protocol/FINAL_PROJECT_PLAN.md") for k in
             ("Query signal","Reselection timing","Granularity","Surrounding content composition","Sink protection (implementation)")])
    path="artifacts/matched-h100-20261209/e0_readjudication.json"
    inp.files[ROOT/path]=(digest(ROOT/path),"0acd9de008e43f429314a327495214b2b2967c47")
    rows=[]
    for r in json.loads((ROOT/path).read_bytes()):
        n=len(set(p["pos"] for p in r["pairs"]))
        rows.append(([task(r["task"]),n,"Pass" if r["original_passed"] else "Fail","Pass" if r["passed"] else "Fail",
                      r["original_tie_flips"],r["tie_flips"],r["max_logit_delta"]],n,"E0 qualification",REPLAY,path))
    b.table("A-E0","E0   /   Original and amended adjudications","128K  /  H100 matched replay  /  same saved logits and selections",
            ["Task","Items","Original <","Amended ≤","Original ties","Amended ties","Max abs. logit Δ"],rows,
            "Only the inclusive BF16 margin boundary changed. Multikey-3 had an equality at the first differing token. Budget, ID agreement and finite-logit gates still apply.")
    src=rel("matched_development/arms.csv")
    corrected_src=rel(CORRECTION+"diagnostics/arm-scores.csv")
    corrected={r["arm"]:r for r in csvread(ROOT/corrected_src) if r["task"]==MK and r["n"]=="50"}
    devrows=[]
    for r in csvread(ROOT/src):
        arm=r["arm"]
        fixed=corrected.get(arm) if r["task"]==MK else None
        if fixed:
            vals=[task(MK),arm+" (corrected)",50,float(fixed["official_score"]),int(fixed["cap_hits"]),
                  float(fixed["first_and_across_full_pct"]),float(fixed["first_and_across_full_pct"])]
        else:
            vals=[task(r["task"]),arm,int(r["n"]),float(r["official_score"]),round(int(r["n"])*float(r["cap_hit"])),
                  100*float(r["first_full"]),100*float(r["step_mean_full"])]
        devrows.append((vals,50,DEV,REPLAY,corrected_src if fixed else src))
    b.table("A-development","Development matrix   /   all 28 cells","RULER_50 development  /  128K  /  matched replay",
            ["Task","Arm","n","Score","Cap hits","Target full, first %","Target full, across %"],devrows,
            "E5 uses the corrected low-rank exchange. Coverage uses annotated target spans and the sparse layers of each policy. FullKV is fully visible. Cap hits are counts.")
    src="manifests/fixed150-128k/manifest.json"; manifest=json.loads((ROOT/src).read_bytes())
    rows=[]
    for t,panel in manifest["panels"].items():
        subs=[r for r in manifest["substitutions"] if r["task"]==t]
        rows.append(([task(t),500,len(panel["rows"]),len(subs),len([r for r in manifest["missing"] if r["task"]==t]),
                      "1, 4, 8","2, 3, 6, 7, 9, 0"],150,CONF,"official sample pool",src))
    b.table("A-split","Confirmation sample selection","128K  /  Same official pool and prompt pipeline  /  zero-based positions",
            ["Task","Pool","Accepted","Replacements","Missing","Desired offsets","Fallback order"],rows,
            "In each block of ten (k = 0…49), use 10k + offset. Offset 5 is development. Reject duplicate input hashes or target instances against development and accepted confirmation items. The seed-42 list was superseded.")
    rows=[([s["requested"],s["selected"],", ".join(str(a["position"]) for a in s["tried"])],150,CONF,"official sample pool",src) for s in manifest["substitutions"]]
    b.table("A-substitutions","Confirmation replacement log","Multivalue  /  128K  /  official pool positions",
        ["Requested","Accepted","Rejected in order"],rows,"Each recorded substitution followed a target-instance or input-hash collision. Full per-attempt reasons are retained in the sealed manifest.")
    src=rel("gold_evidence/paired-audit/mask-token-counts.csv")
    rows=[([r["task"],int(r["length"]),int(r["n"]),float(r["median"]),int(r["maximum"]),int(r["above_1920"]),
            max(0,int(r["maximum"])-1920)],50,DEV,"historical oracle diagnostic",src) for r in csvread(ROOT/src)]
    b.table("A-oracle","Oracle in-place mask   /   budget check","Same labeled prompt positions in every layer and head",
            ["Task","Length","n","Median tokens","Max tokens","Above 1,920","Max excess"],rows,
            "The diagnostic imposes no sparse budget. All 128K CWE instances exceed the replay prompt quota. Compare their oracle scores only with unrestricted FullKV.")
    correction_tables(b,audit)
    src=rel("posthoc/paired.csv"); x3=[r for r in csvread(ROOT/src) if r["arm"]=="snap_dense01" and r["reference"]=="snap_correct"]
    x5src=rel("posthoc/prefix/paired.csv")
    x5=[r for r in csvread(ROOT/x5src) if r["arm"]=="snap_correct_prefix" and r["reference"]=="snap_correct"]
    ns=rel("gold_evidence/multikey3-needle/summary.json"); summary=json.loads((ROOT/ns).read_bytes())
    qs=rel("gold_evidence/qa1-restoration/arms.csv"); q=next(r for r in csvread(ROOT/qs) if r["arm"]=="snap_gold")
    checks=[
        (["Control","X3 · dense layers","New wins over Original",sum(int(r["wins"]) for r in x3),100,"Opening the first two layers rescued one answer across the tested tasks."],100,DEV,REPLAY,src),
        (["Superseded","X5 · prefix only","Changed binary outcomes",sum(int(r["wins"])+int(r["losses"]) for r in x5),100,"Prefix-only swaps preserved single-3 and multikey-3 outcomes. QA-1 was untested."],100,DEV,REPLAY,x5src),
        (["Superseded","Defective Gold-needle","Official score",summary["whole_score"],50,"The entire sentence was visible after the first stage displaced high-ranked context."],50,DEV,REPLAY,ns),
        (["Superseded","Defective E5-QA Gold","Wrong despite full document",int(q["full_and_wrong"]),50,"Document Gold inherited the reversed rank and prefix loss."],50,DEV,REPLAY,qs),
        (["Reproduction","3a · Gold repeat","Token-sequence mismatches",summary["repeat_tokens_unequal"],50,"Value-only repeat reproduced the defective outputs and selector hashes."],50,DEV,REPLAY,ns)]
    for r in result("posthoc/prefix/rq3.csv"):
        checks.append((["Superseded","X4 · "+task(r["task"]),"Official score",float(r["snap_gold_prefix"]),50,
                        "Prefix restoration retained other high-rank losses. See A-X4-evictions."],50,DEV,REPLAY,rel("posthoc/prefix/rq3.csv")))
    b.table("A-controls","Controls and superseded results","Post hoc and exploratory checks  /  development  /  128K  /  matched replay",
            ["Status","Check","Quantity","Value","n","Finding or limit"],checks)


def correction_tables(b, audit):
    source=rel(CORRECTION+"diagnostics/prefix.csv")
    prefix={(r["split"],r["task"],r["arm"],r["selector"],r["metric"]):r for r in csvread(ROOT/source)}
    rows=[]
    for (s,t,a,v,m),r in prefix.items():
        if (v,m)!=("corrected","position_zero_heads"): continue
        n=int(r["n"]); split=DEV if n==50 else CONF
        unit="Random" if a=="snap_random" else "Whole-needle Gold" if a=="snap_gold_needle" else "Document Gold" if t=="qa_1" else "Value Gold"
        def pct(selector):
            return [100*float(prefix[s,t,a,selector,metric]["fraction"]) for metric in ("position_zero_heads","full_heads")]
        src=source
        if a=="snap_gold_needle":
            legacy,=(x for x in audit if x["arm"]=="whole-needle Gold")
            old=[legacy["position_zero_pct"],legacy["full_prefix_pct"]]
            src=both(source,legacy["source"])
        else: old=pct("defective")
        rows.append(([task(t),unit,"dev" if n==50 else "confirm",n,int(r["head_observations"]),
                      *pct("original"),*old,*pct("corrected")],n,split,REPLAY,src))
    b.table("A-sink","Opening-prefix visibility by eviction rule","128K  /  matched replay  /  percent of layer/head pairs",[
        "Task","Arm","Split","n","Head pairs","Original pos 0 %","Original prefix %","Defective pos 0 %","Defective prefix %",
        "Corrected pos 0 %","Corrected prefix %"],rows,
        "Each item contributes 36 layers × 32 query heads. Original is the pre-exchange Snap selection. Historical selections were verified by hash. G-only and G+Random force the full prefix in all heads.")
    src=rel(CORRECTION+"primary/primary-versions.csv")
    rows=[]
    for r in csvread(ROOT/src):
        if r["experiment"]!="E5":continue
        n=int(r["n"])
        rows.append((["Corrected · lowest" if r["family_version"]=="registered_low_rank" else "Defective · highest",
                      r["stage"],n,*[float(r[k]) for k in ("left_mean","right_mean","delta_points","ci95_low","ci95_high","p","p_holm")],
                      *[int(r[k]) for k in ("wins","losses","ties")]],n,DEV if n==50 else CONF,REPLAY,src))
    b.table("A-E5-versions","E5   /   registered execution and implementation deviation","Multikey-3  /  128K matched replay  /  value Gold minus matched Random",
            ["Evicted ranks","Split","n","Gold","Random","Δ","Low","High","p","Holm p","W","L","T"],rows,
            "The two versions reuse the same items. Intervals use paired bootstrap. Each Holm p belongs to its own five-test family within split and version.")
    src=rel(CORRECTION+"diagnostics/historical-x4.csv"); rows=[]
    data={(r["task"],r["field"],r["unit"]):r for r in csvread(ROOT/src)}
    fields={"wrong":"High-ranked removals","still_absent_x4":"Still absent after X4","wrong_key":"Distractor key removed",
            "wrong_value":"Distractor value removed","wrong_doc":"Non-gold document removed","still_absent_doc":"Non-gold document still absent"}
    for (t,k,u),r in data.items():
        if u!="one layer/head/item" or k not in fields or int(r["total"])==0: continue
        per_item=data[t,k,"sum over layer/heads per item"]
        rows.append(([task(t),fields[k],int(r["total"]),float(r["median"]),int(r["maximum"]),
                      float(per_item["median"]),int(per_item["maximum"])],50,DEV,REPLAY,src))
    b.table("A-X4-evictions","High-ranked positions lost by historical X4","RULER_50 development  /  128K matched replay  /  n = 50 per task",
            ["Task","Measure","Total slots","Median per head","Max per head","Median per item","Max per item"],rows,
            "Per-item counts sum 1,152 layer/head pairs. Every removed distractor key and value on multikey-3 remained absent after X4.")
    src=rel(CORRECTION+"diagnostics/arm-scores.csv")
    rows=[]
    for r in csvread(ROOT/src):
        n=int(r["n"]); split=DEV if n==50 else CONF
        rows.append(([task(r["task"]),r["arm"],"dev" if n==50 else "confirm",n,float(r["official_score"]),
                      int(r["wrong"]),int(r["full_target_and_wrong"]),float(r["first_and_across_full_pct"])],n,split,REPLAY,src))
    b.table("A-E5-coverage","Errors with the complete target visible","Corrected execution  /  128K matched replay",
            ["Task","Arm","Split","n","Score","Wrong","Fully visible and wrong","Full coverage %"],rows,
            "Fully visible and wrong requires complete evidence in every layer/head pair and an official miss. Target = value for the E5 primary, whole sentence for Gold-needle, document for QA-1. Snap retains its first selection across steps.")
    src=rel(CORRECTION+"diagnostics/rq3-widths.csv")
    for t in (MK,"qa_1"):
        rr=[r for r in csvread(ROOT/src) if r["task"]==t]
        assert len(rr)==50
        for k in ("corrected_width","random_width"):
            width,={int(row[k]) for row in rr}
            b.reference(task(t)+" / "+k,width,len(rr),DEV,REPLAY,src,"prompt positions per layer and head")
        for k in ("layer_heads","unequal_width_heads"):
            b.reference(task(t)+" / "+k,sum(int(row[k]) for row in rr),len(rr),DEV,REPLAY,src,"layer/head/item counts")

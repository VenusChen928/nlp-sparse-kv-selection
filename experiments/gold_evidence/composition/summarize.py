"""Item-level quartiles, paired bootstrap and exact conditional rank-sum tests."""
import argparse
import csv
from math import comb
from pathlib import Path

import numpy as np
from measure import ARMS, MEASURES


def exact(x, group):
    # Distribute labeled items over all subsets of size k. Doubled midranks are integers.
    _, inverse, ties = np.unique(x, return_inverse=True, return_counts=True)
    ranks = (2*np.cumsum(ties) - ties + 1)[inverse]
    k = int(group.sum())
    counts = np.zeros((k+1, k*2*len(x)+1), dtype=np.int64)
    counts[0,0] = 1
    for t in ranks:
        counts[1:, t:] += counts[:-1, :-t].copy()
    observed = ranks[group].sum()
    assert counts[k].sum() == comb(len(x),k)
    return min(1, 2*min(counts[k,:observed+1].sum(),counts[k,observed:].sum())/comb(len(x),k))


def write(out, name, rows):
    with (out/name).open("w") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)


def main(items, out):
    with items.open() as f:
        records = list(csv.DictReader(f))
    summary, paired = [], []
    for task, measures in MEASURES.items():
        arms = {a: sorted([r for r in records if (r['task'],r['arm'])==(task,a)],key=lambda r:int(r['pos'])) for a in ARMS}
        for arm, rows in arms.items():
            assert [int(r["pos"]) for r in rows] == list(range(50))
            for m in measures:
                vals = [float(r[m]) for r in rows if r[m]]
                q1,mid,q3 = np.quantile(vals,[.25,.5,.75]) if vals else ("","","")
                summary.append(dict(task=task,arm=arm,measure=m,n=len(vals),median=mid,q1=q1,q3=q3))
        a,b=arms["Snap+Gold+prefix"],arms["G+Random"]
        group=np.array([float(l["official_item_score"])==0 and float(r["official_item_score"])==100 for l,r in zip(a,b)])
        assert group.sum()==13
        idx=np.random.Generator(np.random.PCG64(42)).integers(50,size=(10000,50))
        for m in measures:
            diff=np.array([float(l[m])-float(r[m]) for l,r in zip(a,b)])
            for p,d in enumerate(diff):
                paired.append(dict(task=task,measure=m,stat="item",pos=p,difference=d,random_only_win=int(group[p])))
            lo,hi=np.quantile(np.median(diff[idx],axis=1),[.025,.975])
            paired.append(dict(task=task,measure=m,stat="summary",median=np.median(diff),ci_low=lo,ci_high=hi,
                               random_win_median=np.median(diff[group]),others_median=np.median(diff[~group]),
                               exact_p=exact(diff,group)))
    out.mkdir(parents=True,exist_ok=True)
    write(out,"summary.csv",summary)
    write(out,"paired.csv",paired)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--items",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    main(a.items,a.output)

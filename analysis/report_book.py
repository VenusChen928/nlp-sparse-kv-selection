"""Numeric lineage and display bindings shared by every report asset."""
import hashlib
import math
import subprocess
from collections import defaultdict, deque
import csv
import io
from numbers import Real

from layout import translate
from report_inputs import ROOT, BASE, dumpcsv, csvread, digest


class Book:
    def __init__(self, out, inputs):
        self.out, self.inputs = out, inputs
        self.data = out/"data"
        self.data.mkdir(parents=True, exist_ok=True)
        self.numbers, self.plots, self.tables, self.bindings, self.references = [], [], [], [], []
        self.sources = {}
        self.published_ids = defaultdict(deque)
        self.last_id = 0
        if inputs is not None:
            # The four-arm release is already used as a citation index in the writing packet.
            baseline = subprocess.check_output(["git","-C",str(ROOT),"show","52b957a:" + translate("exhibits/numbers.csv", reverse=True)],text=True)
            for row in csv.DictReader(io.StringIO(baseline)):
                ident = tuple(row[k] for k in ("asset","meaning","n","dataset","protocol","unit"))
                self.published_ids[ident].append(row["id"])
                self.last_id = max(self.last_id,int(row["id"][1:]))

    def source(self, names):
        revisions=[]
        for name in names.split("|"):
            if name not in self.sources:
                path=ROOT/name
                if path in self.inputs.files:
                    sha,rev=self.inputs.files[path]
                elif "*" in name:
                    files=sorted(ROOT.glob(name))
                    assert files
                    pairs=[self.inputs.files[f] for f in files]
                    sha=hashlib.sha256("".join(h for h,_ in pairs).encode()).hexdigest()
                    rev=pairs[0][1]
                    assert all(r==rev for _,r in pairs)
                else:
                    sha=digest(path)
                    blob=subprocess.check_output(["git","-C",str(ROOT),"hash-object","--",name],text=True).strip()
                    pinned=subprocess.run(["git","-C",str(ROOT),"rev-parse","--verify",f"{BASE}:{name}"],
                                          capture_output=True,text=True)
                    rev=BASE if pinned.stdout.strip()==blob else subprocess.check_output(
                        ["git","-C",str(ROOT),"log","-1","--format=%H","--",name],text=True).strip()
                    assert subprocess.check_output(["git","-C",str(ROOT),"rev-parse",f"{rev}:{name}"],
                                                   text=True).strip()==blob, name
                self.sources[name]=(sha,rev)
            revisions.append(self.sources[name][1])
        return "|".join(dict.fromkeys(revisions))

    def number(self,asset,meaning,value,n,split,protocol,source,unit):
        assert isinstance(value,Real) and math.isfinite(value)
        ident = (asset,meaning,str(n),split,protocol,unit)
        if self.published_ids[ident]:
            key = self.published_ids[ident].popleft()
        else:
            self.last_id += 1
            key = f"M{self.last_id:05d}"
        self.numbers.append(dict(id=key,meaning=meaning,value=value,n=n,dataset=split,protocol=protocol,
                                 unit=unit,source_file=source,source_commit=self.source(source),asset=asset))
        return key

    def point(self,fig,panel,category,series,value,n,split,protocol,source,unit):
        key=self.number(fig,f"{panel} | {category} | {series}",value,n,split,protocol,source,unit)
        self.plots.append(dict(asset=fig,panel=panel,category=category,series=series,id=key,value=value))

    def reference(self,meaning,value,n,split,protocol,source,unit):
        key=self.number("Reference",meaning,value,n,split,protocol,source,unit)
        self.references.append(dict(id=key,meaning=meaning,value=value))

    def table(self,asset,title,subtitle,columns,rows,note=""):
        content=[]
        for i,(cells,n,split,protocol,src) in enumerate(rows,1):
            assert len(cells)==len(columns),(asset,cells,columns)
            row=dict(zip(columns,cells))
            ident=" / ".join(" ".join(x.split()) for col,x in row.items()
                             if isinstance(x,str) and x and col!="Decoded output")[:240]
            if "Subset pos." in row:
                ident=f"{title} / subset position {row['Subset pos.']} / {ident}"
            for col,val in row.items():
                if isinstance(val,Real):
                    cell_n,cell_split,cell_src=n,split,src
                    if asset=="T-primary":
                        from layout import translate
from report_inputs import DEV, CONF
                        development=col.startswith("D ")
                        cell_n,cell_split=(50,DEV) if development else (150,CONF)
                        cell_src=src.split("|")[0 if development else 1]
                    key=self.number(asset,f"{ident} | {col}",val,cell_n,cell_split,protocol,cell_src,col)
                    self.bindings.append(dict(asset=asset,row=i,column=col,id=key))
            content.append(row)
        dumpcsv(self.data/(asset+".csv"),content)
        self.tables.append(dict(asset=asset,title=title,subtitle=subtitle,note=note))

    def finish(self):
        dumpcsv(self.out/"numbers.csv",sorted(self.numbers,key=lambda r:r["id"]))
        dumpcsv(self.data/"figure-data.csv",self.plots)
        dumpcsv(self.data/"reference-values.csv",self.references)
        dumpcsv(self.data/"table-bindings.csv",self.bindings)
        dumpcsv(self.data/"tables.csv",self.tables)
        dumpcsv(self.data/"source-digests.csv",[dict(source_file=k,sha256=v[0],source_commit=v[1])
                                                 for k,v in sorted(self.sources.items())])
        self.verify()

    def verify(self):
        ledger={r["id"]:float(r["value"]) for r in csvread(self.out/"numbers.csv")}
        assert len((self.out/"numbers.csv").read_text().splitlines())==len(ledger)+1
        seen=set()
        for r in csvread(self.data/"figure-data.csv")+csvread(self.data/"reference-values.csv"):
            assert ledger[r["id"]]==float(r["value"])
            seen.add(r["id"])
        tables={t["asset"]:csvread(self.data/(t["asset"]+".csv")) for t in self.tables}
        for r in csvread(self.data/"table-bindings.csv"):
            assert ledger[r["id"]]==float(tables[r["asset"]][int(r["row"])-1][r["column"]])
            seen.add(r["id"])
        if any(not k.startswith("M") for k in ledger):
            from paper_ledger import supplement
            for row in supplement():
                assert ledger[row["id"]] == float(row["value"])
                seen.add(row["id"])
        assert seen==set(ledger)



def rel(folder):
    return "results/"+folder


def result(path):
    return csvread(ROOT/rel(path))

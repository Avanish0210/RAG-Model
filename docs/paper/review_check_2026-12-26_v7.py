"""Independent recalculation for independent_review_2026-12-26_v7.md: E58, E59 and E60 of paper version 7.
Reads raw files only and imports no project code. Run from the repository root."""
import glob,json,numpy as np,pandas as pd
B="eval/RAG-Research/results/";E=[40,80,120,160,240,320,480,640];TOL=1e-9;rng=np.random.default_rng(700)
man=lambda p:json.load(open(p+"/manifest.json"))["args"]
short=lambda m:"arctic" if "arctic" in m else "marco" if "marco" in m else "nomic"
OLD={"hosts":{"arctic":"calib_ms/20261226-164421","nomic":"calib_ms/20261226-165811","marco":"calib_ms/20261226-162312"},"sites":{"arctic":"calib_se_gen/20261226-184540","nomic":"calib_se_gen/20261226-185736","marco":"calib_se_gen/20261226-182700"}}
jobs=[("hosts",p,B+OLD["hosts"][short(man(p)["model"])]) for p in sorted(glob.glob(B+"calib_ms_gen2/*"))]+[("sites",p,B+OLD["sites"][short(man(p)["model"])]) for p in sorted(glob.glob(B+"calib_se_gen2/*"))]
key=lambda p:(short(man(p)["model"]),man(p)["seed"],man(p)["zipf"]);old={key(p):p for p in glob.glob(B+"calib/*")}
jobs+=[("con",p,old[key(p)]) for p in sorted(glob.glob(B+"calib_bgen/*"))]
rows=[];base=[]
for c,p,o in jobs:
  mod=short(man(p)["model"]);lay="" if c!="con" else f"{man(p)['seed']}/{man(p)['zipf']}/"
  x=pd.read_csv(p+"/recall.csv");L=pd.read_csv(o+"/latency.csv").groupby(["tenant","ef"]).ms.median().unstack()
  dup=x.duplicated(["tenant","source","qid","ef"]).sum();nan=x["recall@10"].isna().sum();n=0
  own={t:set(g.qid) for t,g in x[x.source=="own_eval"].groupby("tenant")};bad=0
  M={k:g.pivot(index="qid",columns="ef",values="recall@10")[E].to_numpy() for k,g in x.groupby(["tenant","source"])};S=x.groupby("tenant").tenant_size.first()
  allown=set().union(*own.values()) if c!="con" else set()
  for (t,s),g in x[x.source=="borrowed"].groupby(["tenant","source"]):bad+=len(set(g.qid)&(allown|own.get(t,set())))
  for t in S.index:
    if (t,"own_eval") not in M:continue
    n+=1;ev=np.append(M[t,"own_eval"].mean(0),1);l=np.append(L.loc[t,E],L.loc[t,0])
    base.append((c,mod,ev[0],*[M[t,s][:,0].mean() for s in("generated","generated2","borrowed")]))
    for s in("generated","generated2","borrowed"):
      A=M[t,s];lb=np.array([np.percentile(rng.multinomial(50,[.02]*50,200)/50@A[rng.choice(len(A),50,replace=False)],5,axis=0) for _ in range(200)])
      for g in(.95,.98):
        u=lb>=g-TOL;k=np.where(u.any(1),u.argmax(1),8);rows.append((c,mod,g,s,lay+str(t),S[t],(ev>=g-TOL)[k].mean(),l[k].mean()))
    for g in(.95,.98):rows.append((c,mod,g,"320",lay+str(t),S[t],float(ev[5]>=g-TOL),l[5]))
  print(c,mod,p[-15:],"tenants",n,"rows",len(x),"dup",dup,"nan",nan,"evaluation queries used for borrowing",bad,flush=True)
D=pd.DataFrame(rows,columns="corpus model tg src t size met ms".split());C=D.groupby(["corpus","src","model","tg"])[["met","ms"]].mean()
print(C.groupby(["corpus","src"]).agg(met=("met","mean"),low=("met","min"),n95=("met",lambda v:(v>=.95).sum()),ms=("ms","mean")).round(4).to_string());print(C.unstack(["model","tg"]).round(3).to_string())
print(pd.DataFrame(base,columns="corpus model own gen1 gen2 borrowed".split()).groupby(["corpus","model"]).mean().round(3).to_string())
for c,x in D.groupby("corpus"):
  W=x.groupby(["t","src"])[["met","ms"]].mean().unstack();sz=x.groupby("t")["size"].first().reindex(W.index);i=rng.integers(0,len(W),(5000,len(W)))
  big=(sz>30000) if c=="con" else sz.rank(ascending=False)<=10;print(c,"largest",int(big.sum()),W["met"][big].mean().round(3).to_dict())
  for a,b in(("generated","borrowed"),("generated2","borrowed"),("generated2","generated"),("generated","320"),("generated2","320")):
    d=(W["met"][a]-W["met"][b]).to_numpy()*100;u,v=W["ms"][a].to_numpy(),W["ms"][b].to_numpy();print("  ",a,"-",b,d.mean().round(2),np.percentile(d[i].mean(1),[2.5,97.5]).round(2),"time",(u.mean()/v.mean()).round(2),np.percentile(u[i].mean(1)/v[i].mean(1),[2.5,97.5]).round(2))
print("\nLOAD");G=[]
for p in sorted(glob.glob(B+"calib_load_gen/*/"))+glob.glob(B+"calib_load_gen_overlap/*/"):
  x=pd.read_csv(p+"cells.csv");m=x.groupby("arm")[["tps","p95"]].median();sp=x.groupby("arm").tps.agg(lambda v:v.max()/v.min()-1).max();print(p[len(B):],short(man(p)["model"]),"cells",len(x),"spread",round(sp,3),m.tps.round(0).to_dict())
  for t in("95","98"):
    for a,b in(("gen","ef320"),("gen","bor"),("gen","one"),("one","ef320")):
      f=lambda q:q if q=="ef320" else q+t
      G.append(("overlap" if "overlap" in p else "main",a+"/"+b,m.tps[f(a)]/m.tps[f(b)],m.p95[f(a)]/m.p95[f(b)]))
print(pd.DataFrame(G,columns="run ratio tps p95".split()).groupby(["run","ratio"]).agg(tps=("tps",lambda v:np.exp(np.log(v).mean())),lo=("tps","min"),hi=("tps","max"),p95=("p95",lambda v:np.exp(np.log(v).mean()))).round(3).to_string())

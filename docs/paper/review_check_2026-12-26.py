"""Independent recalculation used by independent_review_2026-12-26.md. Reads the raw recall.csv/latency.csv only; imports no project code.
stored_x3 and stored_goal* are exploratory baselines added by the reviewer after the results were known. Run from the repository root."""
# independent re-implementation (exact bootstrap by numpy choice; does not import project code)
import numpy as np,pandas as pd
B="eval/RAG-Research/results/"
SETS={"built_arctic":("calib",["20261225-170022","20261225-170803","20261225-171558","20261225-172249"]),"built_nomic":("calib",["20261225-173015","20261225-174523","20261225-180030","20261225-181358"]),
"se_arctic":("calib_se",["20261226-000507","20261226-001235"]),"se_nomic":("calib_se",["20261226-002000","20261226-003327"])}
rng=np.random.default_rng(777); E=[40,80,120,160,240,320,480,640]
def pick(M,t):
    n=len(M); idx=rng.integers(0,n,(300,n)); lb=np.percentile(M[idx].mean(1),5,axis=0); ok=lb>=t-1e-9
    return int(np.argmax(ok)) if ok.any() else 8
for name,(d,rs) in SETS.items():
  R=[];bias=[];leak=0;ntot=0
  for r in rs:
    x=pd.read_csv(f"{B}{d}/{r}/recall.csv"); l=pd.read_csv(f"{B}{d}/{r}/latency.csv").groupby(["tenant","ef"]).ms.median().unstack()
    m={(t,s):g.pivot(index="qid",columns="ef",values="recall@10")[E].to_numpy() for (t,s),g in x.groupby(["tenant","source"])}
    q=x[x.ef==40]
    ev=set(q[q.source=="own_eval"].qid); leak+=len(ev&set(q[q.source.isin(["own_cal","borrowed"])].qid))
    ts=sorted(x.tenant.unique()); ntot+=len(ts); size=x.groupby("tenant").tenant_size.first()
    pool={s:[(lambda M:M)(m[t,s]) for t in ts if (t,s) in m] for s in ("borrowed",)}
    for tg in (.95,.98):
      G=[pick(np.vstack([M[rng.choice(len(M),50,replace=False)] for M in pool["borrowed"]]),tg) for _ in range(5)]
      for t in ts:
        if (t,"own_eval") not in m or len(m[t,"own_eval"])<50: continue
        e=np.append(m[t,"own_eval"].mean(0),1.); lat=np.append(l.loc[t,E].to_numpy(),l.loc[t,0])
        P={"default":[0],"fix80":[1],"fix120":[2],"fix240":[4],"one_ef":G}
        for s,k in (("stored",50),("borrowed",50),("own_cal",50),("own_cal",10)):
          M=m.get((t,s)); 
          if M is not None and len(M)>=k: P[f"{s}{k}"]=[pick(M[rng.choice(len(M),k,replace=False)],tg) for _ in range(30)]
        # exploratory: stored vectors with stricter internal goals
        M=m[t,"stored"]
        for st in (.99,.995): P[f"stored_goal{st}"]=[pick(M[rng.choice(len(M),50,replace=False)],st) for _ in range(30)]
        P["stored_x3"]=[min(8,[2,4,5,6,7,7,8,8,8][k]) for k in P["stored50"]]
        for p,k in P.items(): k=np.array(k); R.append((r,t,size[t],tg,p,(e[k]>=tg-1e-9).mean(),lat[k].mean(),(k==8).mean()))
    for t in ts:
      if (t,"own_eval") in m and len(m[t,"own_eval"])>=50: bias.append((r,t,m[t,"own_eval"][:,0].mean(),m[t,"stored"][:,0].mean(),m[t,"borrowed"][:,0].mean()))
  D=pd.DataFrame(R,columns="run t size tg p met ms ex".split()); u=["t"] if d=="calib_se" else ["run","t"]
  print("\n==",name,"indexed",ntot,"units",D.groupby(u).ngroups,"eval/cal query overlap",leak)
  print(D.groupby(["tg","p"]).agg(met=("met","mean"),ms=("ms","mean"),ex=("ex","mean"),n=("met","size")).unstack(0).round(3).to_string())
  b=pd.DataFrame(bias,columns="run t own st bo".split()).groupby(u)[["own","st","bo"]].mean(); print("own %.3f stored %.3f borrowed %.3f | stored>own %.3f borrowed<=own %.3f"%(*b.mean(),(b.st>b.own).mean(),(b.bo<=b.own).mean()))
  z=D[(D.tg==.95)].groupby(u+["p"]).agg(met=("met","mean"),ms=("ms","mean")).unstack()
  own=z["ms"]["own_cal50"].dropna().index; print("ms ratio borrowed/own %.2f borrowed/one %.2f  median-of-tenant ratio b/own %.2f"%(z["ms"]["borrowed50"][own].mean()/z["ms"]["own_cal50"][own].mean(),z["ms"]["borrowed50"].mean()/z["ms"]["one_ef"].mean(),(z["ms"]["borrowed50"][own]/z["ms"]["own_cal50"][own]).median()))
  big=D[(D.tg==.95)&(D["size"]>30000)]; print("big n",big.groupby(u).ngroups,big.groupby("p").met.mean().round(3).to_dict())
  if d=="calib": 
    s=D[(D.tg==.95)&(D.p=="default")]; print("scored size median",s["size"].median(),"min",s["size"].min(),"unique per-layout tenants")
  fi=z["met"]; dd=(fi["borrowed50"]-fi["fix120"]); bb=dd.to_numpy()[rng.integers(0,len(dd),(4000,len(dd)))].mean(1); print("borrowed - fix120: %.3f [%.3f,%.3f]"%(dd.mean(),*np.percentile(bb,[2.5,97.5])))

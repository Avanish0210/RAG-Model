"""Independent recalculation for independent_review_2026-12-26_v2.md. Reads raw recall.csv/latency.csv only; imports no project code.
fixed*, stored_x5.. are exploratory baselines added by the reviewer after the results were known. Run from the repository root."""
import numpy as np,pandas as pd
B="eval/RAG-Research/results/";E=[40,80,120,160,240,320,480,640]
SETS={"built_arctic":("calib",["20261225-170022","20261225-170803","20261225-171558","20261225-172249"]),"built_nomic":("calib",["20261225-173015","20261225-174523","20261225-180030","20261225-181358"]),"built_marco":("calib",["20261226-021733","20261226-023352","20261226-024944","20261226-030346"]),
"se_arctic":("calib_se",["20261226-000507","20261226-001235"]),"se_nomic":("calib_se",["20261226-002000","20261226-003327"]),"se_marco":("calib_se",["20261226-031719","20261226-033124"])}
rng=np.random.default_rng(777)
def pick(M,t):
    n=len(M);lb=np.percentile(M[rng.integers(0,n,(300,n))].mean(1),5,axis=0);ok=lb>=t-1e-9
    return int(np.argmax(ok)) if ok.any() else 8
def up(k,m):
    if k==8: return 8
    w=[i for i,e in enumerate(E) if e>=E[k]*m]
    return w[0] if w else 8
rows=[]
for name,(d,rs) in SETS.items():
  bias=[];leak=0;tot=0
  for r in rs:
    x=pd.read_csv(f"{B}{d}/{r}/recall.csv");l=pd.read_csv(f"{B}{d}/{r}/latency.csv").groupby(["tenant","ef"]).ms.median().unstack()
    m={k:g.pivot(index="qid",columns="ef",values="recall@10")[E].to_numpy() for k,g in x.groupby(["tenant","source"])}
    q=x[x.ef==40];leak+=len(set(q[q.source=="own_eval"].qid)&set(q[q.source.isin(["own_cal","borrowed"])].qid))
    ts=sorted(x.tenant.unique());tot+=len(ts);S=x.groupby("tenant").tenant_size.first()
    ev=[t for t in ts if len(m.get((t,"own_eval"),()))>=50]
    for t in ev: bias.append((r,t,m[t,"own_eval"][:,0].mean(),m[t,"stored"][:,0].mean(),m[t,"borrowed"][:,0].mean()))
    for tg in (.95,.98):
      G=[pick(np.vstack([m[t,"borrowed"][rng.choice(200,50,replace=False)] for t in ts]),tg) for _ in range(5)]
      for t in ev:
        e=np.append(m[t,"own_eval"].mean(0),1.);L=np.append(l.loc[t,E].to_numpy(),l.loc[t,0])
        dr=lambda s:[pick(m[t,s][rng.choice(len(m[t,s]),50,replace=False)],tg) for _ in range(30)]
        st=dr("stored");bo=dr("borrowed")
        P={"stored":st,"borrowed":bo,"one_borrowed":G,"procedure":[max(G[i%5],b) for i,b in enumerate(bo)]}
        for k in (2,3,4,5,6,8): P[f"stored_x{k}"]=[up(i,k) for i in st]
        for i,f in enumerate(E): P[f"fixed{f}"]=[i]
        if len(m.get((t,"own_cal"),()))>=50: P["own50"]=dr("own_cal")
        for p,k in P.items(): k=np.array(k);rows.append((name,r,t,S[t],tg,p,(e[k]>=tg-1e-9).mean(),L[k].mean()))
  b=pd.DataFrame(bias,columns="run t own st bo".split()).groupby(["t"] if d=="calib_se" else ["run","t"])[["own","st","bo"]].mean()
  print(name,"indexed",tot,"units",len(b),"leak",leak,"own/st/bo",b.mean().round(3).tolist(),"stored>own",round((b.st>b.own).mean(),3),"borrowed<=own",round((b.bo<=b.own).mean(),3))
D=pd.DataFrame(rows,columns="set run t size tg p met ms".split())
g=D.groupby(["p","tg","set"]).agg(met=("met","mean"),ms=("ms","mean")).unstack([1,2])
print("\nSHARE\n",(g["met"]*100).round(1).to_string());print("\nMS\n",g["ms"].round(2).to_string())
s=g["met"];print("\nsettings of 12 with share >=95%:\n",pd.DataFrame({"n":(s>=.95).sum(axis=1),"worst":(s.min(axis=1)*100).round(1),"mean_ms":g["ms"].mean(axis=1).round(2)}).to_string())
big=D[(D["size"]>30000)&D["set"].str.startswith("built")&D.p.isin(["borrowed","stored_x4","fixed480"])];print(big.groupby(["set","tg","p"]).met.agg(["mean","size"]).unstack().round(3).to_string())

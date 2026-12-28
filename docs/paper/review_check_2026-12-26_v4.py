"""Independent recalculation of Table VI (and the time of Section V-E) of paper version 4 for independent_review_2026-12-26_v4.md.
Reads raw recall.csv/latency.csv only; imports no project code. Run from the repository root."""
import re,numpy as np,pandas as pd
ns={};exec(re.search(r'^B=.*?^"se_arctic".*?$',open("docs/paper/review_check_2026-12-26_v2.py",encoding="utf-8").read(),re.S|re.M)[0],ns);SETS,B,E=ns["SETS"],ns["B"],ns["E"]
rng=np.random.default_rng(4);o=[];T=[]
for n,(d,rs) in SETS.items():
  for r in rs:
    x=pd.read_csv(f"{B}{d}/{r}/recall.csv");size=x.groupby("tenant").tenant_size.first()
    lat=pd.read_csv(f"{B}{d}/{r}/latency.csv").groupby(["tenant","ef"]).ms.median().unstack()
    m={k:g.pivot(index="qid",columns="ef",values="recall@10")[E].to_numpy() for k,g in x.groupby(["tenant","source"])}
    for t in size.index:
      if len(m.get((t,"own_eval"),()))<50: continue
      ev=m[t,"own_eval"].mean(0)
      for s in ("stored","borrowed","own_cal"):
        if len(m.get((t,s),()))<50: continue
        M=m[t,s];lb=np.array([np.percentile(rng.multinomial(50,[.02]*50,200)/50@M[rng.choice(len(M),50,replace=False)],5,axis=0) for _ in range(300)])
        for tg in (.95,.98):
          ap=(lb>=tg-1e-9)
          if s=="borrowed":
            k=np.where(ap.any(1),ap.argmax(1),8);L=np.append(lat.loc[t,E].to_numpy(),lat.loc[t,0]);T.append((n,tg,t,r,size[t],L[k].mean()))
          for i,ef in enumerate(E): o.append((n,r,t,size[t],tg,ef,s,ev[i]>=tg-1e-9,ap[:,i].mean()))
D=pd.DataFrame(o,columns="set run t size tg ef src ok ap".split());D["corpus"]=np.where(D.set.str.startswith("se_"),"sites","constr")
f=lambda g:(g.pivot_table(index=g.index.names[0] if g.index.names[0] else "ef",columns=["ok","src"],values="ap")*100)
print("too low per step",D[(D.src=="stored")&~D.ok].groupby("ef").size().to_dict())
print((D.pivot_table(index="ef",columns=["ok","src"],values="ap")*100).round(1).to_string())
print(D[(D.src=="stored")&~D.ok].groupby("corpus").size().to_dict());print((D.pivot_table(index="corpus",columns=["ok","src"],values="ap")*100).round(2).to_string())
z=D[(D.src=="borrowed")&(D.ef==320)];print("320 constr too low",z[(z.corpus=="constr")&~z.ok][["set","run","t","size","tg","ap"]].round(2).to_string());print("good rejected arctic sites .98",round(100-100*z[(z.set=="se_arctic")&(z.tg==.98)&z.ok].ap.mean(),1))
print("above 240, constructed, too low: tenants",D[(D.src=="borrowed")&(D.ef>240)&(D.corpus=="constr")&~D.ok].groupby(["set","run","t","size"]).size().to_string())
for c,(a,b) in {"default, arctic only":("arctic",40)}.items(): pass
w=D[(D.ef==40)&~D.ok&(D.src!="own_cal")];print("ef40 too low by set",(w.pivot_table(index="set",columns="src",values="ap")*100).round(1).assign(n=w[w.src=="stored"].groupby("set").size()).to_string())
print("mean over 12 cases, borrowed ms",round(pd.DataFrame(T,columns="s tg t r size ms".split()).groupby(["s","tg"]).ms.mean().mean(),3))

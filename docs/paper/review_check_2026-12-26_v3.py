"""Independent check for independent_review_2026-12-26_v3.md: do borrowed queries tell a good fixed ef_search from a bad one? Exploratory, made after the results. Reads raw recall.csv only. Run from the repository root."""
import re,numpy as np,pandas as pd
ns={};exec(re.search(r'^B=.*?^"se_arctic".*?$',open("docs/paper/review_check_2026-12-26_v2.py",encoding="utf-8").read(),re.S|re.M)[0],ns);SETS,B,E=ns["SETS"],ns["B"],ns["E"]
rng=np.random.default_rng(5);o=[]
for n,(d,rs) in SETS.items():
  for r in rs:
    x=pd.read_csv(f"{B}{d}/{r}/recall.csv");m={k:g.pivot(index="qid",columns="ef",values="recall@10")[E].to_numpy() for k,g in x[x.source.isin(["borrowed","own_eval","stored"])].groupby(["tenant","source"])}
    for t in x.tenant.unique():
      if len(m.get((t,"own_eval"),()))<50: continue
      for ef in (40,240,320):
        i=E.index(ef)
        for tg in (.95,.98):
          ok=m[t,"own_eval"][:,i].mean()>=tg-1e-9
          for s in ("borrowed","stored"):
            M=m[t,s][:,i];p=np.mean([np.percentile(rng.multinomial(50,[.02]*50,200)/50@M[rng.choice(len(M),50,replace=False)],5)>=tg-1e-9 for _ in range(30)])
            o.append((n,tg,ef,s,ok,p,ok*p,(1-ok)*p))
D=pd.DataFrame(o,columns="set tg ef src truly_ok approved right wrong".split())
g=D.groupby(["ef","src","set","tg"])[["truly_ok","approved","wrong"]].mean()*100
print(g.loc[[320]].round(1).to_string());print(g.loc[[240]].xs("borrowed",level="src").round(1).to_string())
q=D.groupby(["ef","src"]).agg(ok=("truly_ok","sum"),r=("right","sum"),w=("wrong","sum"),n=("right","size"));q["good_approved"]=q.r/q.ok;q["bad_approved"]=q.w/(q.n-q.ok);print(q.round(3).to_string())

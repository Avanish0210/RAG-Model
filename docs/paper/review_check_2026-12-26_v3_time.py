"""Repeats the project's own borrowed-query policy 40 times (50 draws each) to test the 2.80 ms average of version 3. Run from the repository root."""
import sys,re;sys.path.insert(0,"eval")
import numpy as np,pandas as pd
from concurrent.futures import ProcessPoolExecutor
from ragbench import calib_policy as cp
ns={};exec(re.search(r'^B=.*?^"se_arctic".*?$',open("docs/paper/review_check_2026-12-26_v2.py",encoding="utf-8").read(),re.S|re.M)[0],ns);SETS,B=ns["SETS"],ns["B"]
def one(a):
  n,d,r,seed=a;cp.DIR=d;rng=np.random.default_rng(seed);m,size,efs=cp.matrices(r);x=pd.read_csv(f"{B}{d}/{r}/latency.csv").groupby(["tenant","ef"]).ms.median().unstack();out=[]
  for t in size.index:
    if len(m.get((t,"own_eval"),()))<50: continue
    L=np.append(x.loc[t,efs].to_numpy(),x.loc[t,0])
    for tg in (.95,.98):
      k=np.array([cp.choose(cp.sub(m[t,"borrowed"],50,rng),tg,rng) for _ in range(2000)]);v=L[k].reshape(40,50).mean(1)
      out+=[(n,r,t,size[t],tg,b,y,(k.reshape(40,50)[b]==len(efs)).sum(),L[-1]) for b,y in enumerate(v)]
  return out
if __name__=="__main__":
  J=[(n,d,r,900+i*10+j) for i,(n,(d,rs)) in enumerate(SETS.items()) for j,r in enumerate(rs)]
  with ProcessPoolExecutor(6) as ex: D=pd.DataFrame(sum(ex.map(one,J),[]),columns="set run tenant size tg block ms nex exms".split())
  c=D.groupby(["set","tg","block"]).ms.mean().unstack();m=c.mean();print("40 separate repeats with project code: mean %.3f sd %.3f min %.3f max %.3f"%(m.mean(),m.std(),m.min(),m.max()))
  A=B+"calib_analysis/";p={}
  for n in SETS:
    f=n.replace("built_","")
    for tg in (.95,.98): z=pd.read_csv(f"{A}{f}_{tg}.csv");z=z[z.policy=="borrowed"];p[n,tg]=z.ms.mean();
  T=pd.DataFrame({"project":pd.Series(p),"mean":c.mean(axis=1),"sd":c.std(axis=1),"max":c.max(axis=1)});print(T.round(3).to_string());print(T.mean().round(3).to_dict())
  g=pd.concat([pd.read_csv(A+"margin.csv"),pd.read_csv(A+"margin_marco.csv")]);g=g[g.policy=="borrowed"].groupby(["corpus","model","target"]).ms.mean();print("project second draw (E48/E49)",round(g.mean(),3),len(g));print(g.round(2).to_string())
  for f,n in (("nomic","built_nomic"),("marco","built_marco")):
    z=pd.read_csv(f"{A}{f}_0.98.csv");z=z[z.policy=="borrowed"].set_index(["run","tenant"]);q=D[(D.set==n)&(D.tg==.98)].groupby(["run","tenant"]).agg(ms=("ms","mean"),nex=("nex","mean"),ex=("exms","first"),size=("size","first"));q["proj"]=z.ms;q["proj_nex"]=z.exact_share*50;q["d"]=(q.proj-q.ms)/len(q);print(n,q.sort_values("d",key=abs).tail(4).round(3).to_string())

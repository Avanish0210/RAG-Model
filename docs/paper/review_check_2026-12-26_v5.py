"""Independent recalculation for independent_review_2026-12-26_v5.md. Reads raw recall.csv/latency.csv only; imports no project code.
Checks the learned value, its rivals, the size split, the shifts, the size guard and the check of a given setting on the web hosts,
and adds two exploratory results that the paper lacks: how the outcome varies between operators, and every fixed step.
Run from the repository root."""
import json,glob,os,numpy as np,pandas as pd
from concurrent.futures import ProcessPoolExecutor
B="eval/RAG-Research/results/";E=[40,80,120,160,240,320,480,640];K=8;TG=(.95,.98);TOL=1e-9
SE={"arctic":"20261226-000507","nomic":"20261226-002000","marco":"20261226-031719"}
H1={"marco":"20261226-162312","arctic":"20261226-164421","nomic":"20261226-165811"};H2={"marco":"20261226-171554","arctic":"20261226-173149","nomic":"20261226-174039"}
def load(p):
  x=pd.read_csv(B+p+"/recall.csv");L=pd.read_csv(B+p+"/latency.csv").groupby(["tenant","ef"]).ms.median().unstack()
  m={k:g.pivot(index="qid",columns="ef",values="recall@10")[E].to_numpy() for k,g in x.groupby(["tenant","source"])}
  s=x.groupby("tenant").tenant_size.first();T=list(s.index);f=lambda q:np.array([np.append(m[t,q].mean(0),1) for t in T])
  q=x[x.ef==40];leak=len(q[q.source=="own_eval"].qid[q[q.source=="own_eval"].qid.isin(q[q.source.isin(["own_cal","borrowed"])].qid)])
  return dict(m=m,T=T,n=s.to_numpy(),ev=f("own_eval"),cal=f("own_cal"),L=np.array([np.append(L.loc[t,E],L.loc[t,0]) for t in T]),leak=leak,bad=int(x["recall@10"].isna().sum()+x.duplicated(["tenant","source","qid","ef"]).sum()))
def approve(D,src,rng,R=200):
  """tenant x draw x ef: lower bounds of the 50-query bootstrap"""
  o=[]
  for t in D["T"]:
    M=D["m"][t,src];o.append([np.percentile(rng.multinomial(50,[.02]*50,200)/50@M[rng.choice(len(M),50,replace=False)],5,axis=0) for _ in range(R)])
  return np.array(o)
def learned(C,g):
  miss=(C<g-TOL).sum(0);ok=(miss+1)/(len(C)+1)<=.05;return int(np.argmax(ok))
def job(a):
  tag,mod,p=a;D=load(p);rng=np.random.default_rng(abs(hash((tag,mod)))%9999 if False else 100+len(tag)*7+len(mod));N=len(D["T"]);r=[];spread=[]
  A={s:approve(D,s,rng) for s in ["borrowed","stored","own_cal"]+(["generated"] if (D["T"][0],"generated") in D["m"] else [])}
  order=np.argsort(D["n"],kind="stable");ev,L=D["ev"],D["L"];chk=[]
  for g in TG:
    ok=ev>=g-TOL;P={s:np.where((v>=g-TOL).any(2),(v>=g-TOL).argmax(2),K) for s,v in A.items()}
    for s,k in P.items(): r.append((tag,mod,g,"all",s,np.mean([ok[i,k[i]].mean() for i in range(N)]),np.mean([L[i,k[i]].mean() for i in range(N)])))
    for j,e in enumerate(E): r.append((tag,mod,g,"all",f"ef {e}",ok[:,j].mean(),L[:,j].mean()))
    w=np.vstack([D["m"][t,"own_cal"] for t in D["T"]]).mean(0);j=int(np.argmax(np.append(w,1)>=g-TOL));r.append((tag,mod,g,"all","pooled logs mean",ok[:,j].mean(),L[:,j].mean()))
    for split in ("random","size"):
      acc={}
      for d in range(1000):
        pm=rng.permutation(N);tr,te=(pm[:40],pm[40:]) if split=="random" else (rng.permutation(order[:N//2])[:40],order[N//2:])
        k=learned(D["cal"][tr],g);b=P["borrowed"][te,d%200];big=D["n"][te]>D["n"][tr].max()
        for nm,kk in (("learned",np.full(len(te),k)),("guard",np.where(big,b,k)),("borrowed",b),("ef 320",np.full(len(te),5))):
          acc.setdefault(nm,[]).append((ok[te,kk].mean(),L[te,kk].mean()))
        if split=="random": spread.append((tag,mod,g,ok[te,k].mean(),E[k] if k<K else 0))
      for nm,v in acc.items(): r.append((tag,mod,g,split,nm,*np.mean(v,0)))
    for s in ("stored","borrowed","own_cal"):
      ap=(A[s]>=g-TOL).mean(1)
      for j,e in enumerate(E): chk+=[(tag,mod,g,s,e,ok[i,j],ap[i,j],D["n"][i]) for i in range(N)]
  return D,r,spread,chk,(tag,mod,N,D["leak"],D["bad"],[round(float((np.array([D["m"][t,s][:,0].mean() for t in D["T"]])>ev[:,0]).mean()),3) for s in A],list(A))
if __name__=="__main__":
  J=[("sites",m,"calib_se/"+r) for m,r in SE.items()]+[("hosts",m,"calib_ms/"+r) for m,r in H1.items()]+[("hosts2",m,"calib_ms/"+r) for m,r in H2.items()]
  with ProcessPoolExecutor(5) as ex: O=list(ex.map(job,J))
  for o in O: print(o[4])
  D=pd.DataFrame(sum([o[1] for o in O],[]),columns="corpus model tg split p met ms".split());D["met"]*=100
  print(D.groupby(["corpus","split","p"]).agg(mean=("met","mean"),worst=("met","min"),ok=("met",lambda v:(v>=95).sum()),ms=("ms","mean")).round(3).to_string())
  print(D[(D.corpus=="hosts")&(D.split=="random")&(D.p=="learned")].round(3).to_string())
  S=pd.DataFrame(sum([o[2] for o in O],[]),columns="corpus model tg met ef".split());print("\nBETWEEN OPERATORS: share of draws of 40 logged tenants in which < 95% / < 90% of new tenants meet the target; 5th percentile")
  print(S.groupby(["corpus","model","tg"]).met.agg(below95=lambda v:(v<.95).mean(),below90=lambda v:(v<.9).mean(),p5=lambda v:v.quantile(.05)).round(3).to_string());print(S.groupby("corpus").met.agg(below95=lambda v:(v<.95).mean(),below90=lambda v:(v<.9).mean()).round(3));print(S[S.corpus=="hosts"].groupby(["model","tg"]).ef.value_counts(normalize=True).round(2).to_string())
  C=pd.DataFrame(sum([o[3] for o in O],[]),columns="corpus model tg src ef ok ap n".split());h=C[C.corpus=="hosts"];print("\nCHECK hosts\n",(h.pivot_table(index="ef",columns=["ok","src"],values="ap")*100).round(1).to_string(),h[(h.src=="stored")&~h.ok].groupby("ef").size().to_dict())
  X={(j[0],j[1]):o[0] for j,o in zip(J,O)};rng=np.random.default_rng(9);sh=[]
  for (c,m),s in X.items():
    if c=="hosts2": continue
    N=len(s["T"])
    for d in range(300):
      pm=rng.permutation(N);tr,te=pm[:40],pm[40:]
      for g in TG:
        k=learned(s["cal"][tr],g);o="hosts" if c=="sites" else "sites";sh.append(("corpus",c+" to "+o,m,g,(X[o,m]["ev"][:,k]>=g-TOL).mean()))
        for y in SE:
          if y!=m: sh.append(("model",c,m+" to "+y,g,(X[c,y]["ev"][te,k]>=g-TOL).mean()))
  s=pd.DataFrame(sh,columns="kind where model tg met".split()).groupby(["kind","where","model","tg"]).met.mean();print("\nSHIFT\n",s.groupby(["kind","where"]).agg(["mean","min"]).round(3).to_string())
  q=[json.loads(l) for l in open("eval/RAG-Research/datasets/msmarco_sites/queries.jsonl",encoding="utf-8")];z=pd.DataFrame([(a["id"].rsplit("/",1)[0],a["id"],a["text"].lower().strip()) for a in q],columns=["h","id","t"]);print("\nhost questions",len(z),"repeated text within host",int(z.duplicated(["h","t"]).sum()),"over all",int(z.duplicated("t").sum()),"repeated id",int(z.id.duplicated().sum()))

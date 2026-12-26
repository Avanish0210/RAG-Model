"""Independent recalculation for independent_review_2026-12-26_v6.md: load test (E55), generated questions (E56), spread (E54).
Reads raw csv files only and imports no project code. Run from the repository root."""
import glob,json,numpy as np,pandas as pd
B="eval/RAG-Research/results/";E=[40,80,120,160,240,320,480,640];TOL=1e-9;rng=np.random.default_rng(606)
gm=lambda v:float(np.exp(np.log(np.asarray(v,float)).mean()))
print("LOAD");rows=[]
for p in sorted(glob.glob(B+"calib_load/2026*/cells.csv")):
  man=json.load(open(p.replace("cells.csv","manifest.json")));x=pd.read_csv(p);m=man["args"]["model"].split("/")[-1][:6]
  print(m,len(x),"cells; tps against n/15 s, largest difference",round(float((x.tps/(x.n/15)-1).abs().max()),3));rows.append(x.assign(m=m))
D=pd.concat(rows);A=D.groupby(["clients","m","arm"])[["tps","p95"]].median()
for k in (1,8,16,32):
  for a,b in (("one","ef320"),("one","bor"),("bor","ef320")):
    r=[A.loc[(k,m,a+g)]/A.loc[(k,m,b if b=="ef320" else b+g)] for m in D.m.unique() for g in("95","98")]
    t=[x.tps for x in r];print(k,a,b,"tps",round(gm(t),3),"p95",round(gm([x.p95 for x in r]),3),"faster",sum(v>1 for v in t),"without best case",round(gm(sorted(t)[:-1]),3))
def load(p):
  x=pd.read_csv(B+p+"/recall.csv");L=pd.read_csv(B+p+"/latency.csv").groupby(["tenant","ef"]).ms.median().unstack();s=x.groupby("tenant").tenant_size.first();T=list(s.index)
  m={k:g.pivot(index="qid",columns="ef",values="recall@10")[E] for k,g in x.groupby(["tenant","source"])}
  return T,s.to_numpy(),m,np.array([np.append(L.loc[t,E],L.loc[t,0]) for t in T]),int(x.duplicated(["tenant","source","qid","ef"]).sum()+x["recall@10"].isna().sum())
SETS={"sites":{"arctic":"calib_se_gen/20261226-184540","nomic":"calib_se_gen/20261226-185736","marco":"calib_se_gen/20261226-182700"},"hosts":{"arctic":"calib_ms/20261226-164421","nomic":"calib_ms/20261226-165811","marco":"calib_ms/20261226-162312"}}
for c,q in SETS.items():
  for m,p in q.items(): assert m in json.load(open(B+p+"/manifest.json"))["args"]["model"].replace("msmarco","marco"),(m,p)
out=[];sp=[];big=[]
for c,q in SETS.items():
  for mod,p in q.items():
    T,n,m,L,bad=load(p);N=len(T);h=n>np.median(n) if N%2==0 else np.argsort(np.argsort(n))>=N//2
    print(c,mod,"tenants",N,"bad rows",bad,"evaluation ids also used to calibrate",sum(len(set(m[t,"own_eval"].index)&(set(m[t,"own_cal"].index)|set(m[t,"borrowed"].index))) for t in T))
    ev=np.array([np.append(m[t,"own_eval"].to_numpy().mean(0),1) for t in T]);cal=np.array([np.append(m[t,"own_cal"].to_numpy().mean(0),1) for t in T])
    for g in (.95,.98):
      ok=ev>=g-TOL
      for s in ("generated","borrowed"):
        K=[]
        for t in T:
          M=m[t,s].to_numpy();lb=np.array([np.percentile(rng.multinomial(50,[.02]*50,200)/50@M[rng.choice(len(M),50,replace=False)],5,axis=0) for _ in range(200)]);u=lb>=g-TOL;K.append(np.where(u.any(1),u.argmax(1),8))
        met=np.array([ok[i,K[i]].mean() for i in range(N)]);ms=np.array([L[i,K[i]].mean() for i in range(N)])
        out.append((c,mod,g,s,met.mean(),met[h].mean(),ms.mean(),ms[h].mean()))
        o=np.argsort(-n)[:10];big.append((c,mod,g,s,met[o[0]],met[o].mean(),ms[o].mean()))
      out.append((c,mod,g,"ef 320",ok[:,5].mean(),ok[h,5].mean(),L[:,5].mean(),L[h,5].mean()))
      low=cal<g-TOL
      for rule in ("5%","none"):
        r=[]
        for _ in range(3000):
          pm=rng.permutation(N);w=low[pm[:40]].sum(0);k=int(np.argmax((w+1)/41<=.05)) if rule=="5%" else int(np.argmax(w==0));r.append((ok[pm[40:],k].mean(),L[pm[40:],k].mean()))
        r=np.array(r);sp.append((c,mod,g,rule,*r.mean(0),(r[:,0]<.95-TOL).mean(),(r[:,0]<.9-TOL).mean()))
O=pd.DataFrame(out,columns="corpus model tg policy met met_large ms ms_large".split());print("\nGENERATED\n",O.round(3).to_string())
print(O.groupby(["corpus","policy"]).agg(met=("met","mean"),worst=("met","min"),large=("met_large","mean"),large_worst=("met_large","min"),ms=("ms","mean"),ms_large=("ms_large","mean")).round(3).to_string())
G=pd.DataFrame(big,columns="corpus model tg policy largest top10 ms_top10".split());print("\nLARGEST TENANTS: share of draws of 50 queries that meet the target\n",G.round(3).to_string());print(G.groupby(["corpus","policy"])[["largest","top10","ms_top10"]].mean().round(3))
S=pd.DataFrame(sp,columns="corpus model tg rule met ms b95 b90".split());print("\nSPREAD\n",S.groupby(["corpus","rule"])[["met","ms","b95","b90"]].mean().round(3))

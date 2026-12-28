"""Independent recalculation for independent_review_2026-12-26_v6_1.md. Reads raw files only and imports no project code.
New here: the whole advice (E57), the ten largest hosts, the older load test, calibration cost, prepared statements and half precision,
and three exploratory checks: a time-weighted reading of the learned value, ladder of fixed values, and the advice when size matters.
Run from the repository root."""
import glob,json,numpy as np,pandas as pd
B="eval/RAG-Research/results/";E=[40,80,120,160,240,320,480,640];TOL=1e-9;rng=np.random.default_rng(611)
def load(p):
  x=pd.read_csv(B+p+"/recall.csv");L=pd.read_csv(B+p+"/latency.csv").groupby(["tenant","ef"]).ms.median().unstack();s=x.groupby("tenant").tenant_size.first();T=list(s.index)
  m={k:g.pivot(index="qid",columns="ef",values="recall@10")[E].to_numpy() for k,g in x.groupby(["tenant","source"])}
  f=lambda q:np.array([np.append(m[t,q].mean(0),1) for t in T])
  return T,s.to_numpy(),m,f("own_eval"),f("own_cal"),np.array([np.append(L.loc[t,E],L.loc[t,0]) for t in T])
def picks(m,T,src,g,R=200):
  K=[]
  for t in T:
    M=m[t,src];lb=np.array([np.percentile(rng.multinomial(50,[.02]*50,200)/50@M[rng.choice(len(M),50,replace=False)],5,axis=0) for _ in range(R)]);u=lb>=g-TOL;K.append(np.where(u.any(1),u.argmax(1),8))
  return np.array(K)
SETS={"sites":{"arctic":"calib_se_gen/20261226-184540","nomic":"calib_se_gen/20261226-185736","marco":"calib_se_gen/20261226-182700"},"hosts":{"arctic":"calib_ms/20261226-164421","nomic":"calib_ms/20261226-165811","marco":"calib_ms/20261226-162312"}}
r=[];top=[]
for c,q in SETS.items():
  for mod,p in q.items():
    T,n,m,ev,cal,L=load(p);N=len(T);order=np.argsort(n,kind="stable")
    for g in(.95,.98):
      ok=ev>=g-TOL;low=cal<g-TOL;G=picks(m,T,"generated",g);W=picks(m,T,"borrowed",g);t10=order[-10:];i10=np.repeat(t10,200)
      top.append((c,mod,g,ok[i10,G[t10].ravel()].mean(),ok[i10,W[t10].ravel()].mean(),ok[t10,5].mean()))
      for split in("random","small tenants logged"):
        for d in range(1000):
          pm=rng.permutation(N);tr,te=(pm[:40],pm[40:]) if split=="random" else (rng.permutation(order[:N//2])[:40],order[N//2:])
          k=int(np.argmax((low[tr].sum(0)+1)/41<=.05));big=n[te]>n[tr].max();kk=np.where(big,G[te,d%200],k);kb=np.where(big,W[te,d%200],k)
          for nm,v in(("learned",np.full(len(te),k)),("advice, generated",kk),("advice, borrowed",kb),("generated for all",G[te,d%200]),("ef 320",np.full(len(te),5))):
            r.append((c,mod,g,split,nm,ok[te,v].mean(),L[te,v].mean(),big.mean(),ok[te,v].mean()<.95-TOL))
D=pd.DataFrame(r,columns="corpus model tg split rule met ms larger below95".split());C=D.groupby(["corpus","split","rule","model","tg"])[["met","ms","larger","below95"]].mean()
print("ADVICE\n",C.groupby(["corpus","split","rule"]).agg(met=("met","mean"),worst=("met","min"),ms=("ms","mean"),larger=("larger","mean"),below95=("below95","mean")).round(3).to_string())
P=pd.DataFrame(top,columns="corpus model tg generated borrowed ef320".split());print("\nTEN LARGEST\n",P.groupby("corpus")[["generated","borrowed","ef320"]].mean().round(3))
print("\nCALIBRATION COST")
for f in sorted(glob.glob(B+"calib_cost/*/cost.csv")):
  x=pd.read_csv(f);s=x[["exact_s"]+[f"ef{e}_s" for e in E]].sum(axis=1);print(json.load(open(f.replace("cost.csv","manifest.json"))).get("args",{}).get("model"),len(x),"total",round(s.sum(),1),"median",round(s.median(),2),"max",round(s.max(),1))
print("\nOLDER LOAD TEST: files");
for a in("partition","partial"):
  for f in sorted(glob.glob(B+f"c3_load/20261225-084906/*{a}*_w0_c16.csv.gz")):
    x=pd.read_csv(f);print(f.split("/")[-1].split("\\")[-1],len(x),list(x.columns)[:12]);print(x.head(2).to_string())
print("\nPREPARED");x=pd.read_csv(B+"prepared/20261225-160805/per_query.csv");print(x.groupby(["layout","mode","bucket"]).agg(r=("recall@10","mean"),p95=("latency_ms",lambda v:v.quantile(.95)),n=("qid","size")).round(3).to_string())
print("\nHALF");x=pd.read_csv(B+"halfprec/20261225-162551/per_query.csv");h=x.groupby(["bucket","arm"]).agg(r=("recall@10","mean"),p95=("latency_ms",lambda v:v.quantile(.95)));print(h.round(2).to_string())

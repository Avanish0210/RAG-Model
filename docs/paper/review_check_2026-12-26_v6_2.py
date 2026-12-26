"""Independent recalculation for independent_review_2026-12-26_v6_2.md: Table VI of paper 6.2, with intervals over tenants.
Reads raw files only and imports no project code. Run from the repository root."""
import numpy as np,pandas as pd
B="eval/RAG-Research/results/";E=[40,80,120,160,240,320,480,640];TOL=1e-9;rng=np.random.default_rng(620)
SETS={"sites":{"arctic":"calib_se_gen/20261226-184540","nomic":"calib_se_gen/20261226-185736","marco":"calib_se_gen/20261226-182700"},"hosts":{"arctic":"calib_ms/20261226-164421","nomic":"calib_ms/20261226-165811","marco":"calib_ms/20261226-162312"}}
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
r=[];pt=[]
for c,q in SETS.items():
  for mod,p in q.items():
    T,n,m,ev,cal,L=load(p);N=len(T);a=np.arange(N)
    for g in(.95,.98):
      ok=ev>=g-TOL;low=cal<g-TOL;G=picks(m,T,"generated",g);W=picks(m,T,"borrowed",g)
      S={k:[np.zeros(N),np.zeros(N),np.zeros(N)] for k in("learned","learned+gen","generated","borrowed","320")}
      for d in range(2000):
        pm=rng.permutation(N);tr,te=pm[:40],pm[40:];k=int(np.argmax((low[tr].sum(0)+1)/41<=.05));j=rng.integers(0,200,len(te));gg=G[te,j]
        for nm,v in(("learned",np.full(len(te),k)),("learned+gen",np.where(n[te]>n[tr].max(),gg,k)),("generated",gg),("borrowed",W[te,j]),("320",np.full(len(te),5))):
          o=ok[te,v];l=L[te,v];r.append((c,mod,g,nm,o.mean(),l.mean(),o.mean()<.95-TOL));S[nm][0][te]+=o;S[nm][1][te]+=l;S[nm][2][te]+=1
      for nm,(o,l,z) in S.items():pt+= [(c,mod,g,nm,t,x,y) for t,x,y in zip(T,o/z,l/z)]
D=pd.DataFrame(r,columns="corpus model tg rule met ms below".split());C=D.groupby(["corpus","rule","model","tg"])[["met","ms","below"]].mean()
print(C.groupby(["corpus","rule"]).agg(met=("met","mean"),worst=("met","min"),ms=("ms","mean"),below=("below","mean")).round(4).to_string())
P=pd.DataFrame(pt,columns="corpus model tg rule t met ms".split())
print("\nGenerated for all minus other rule; 95% bootstrap over tenants (points), and ratio of mean times")
for c,x in P.groupby("corpus"):
  M=x.groupby(["t","rule"])[["met","ms"]].mean().unstack();n=len(M)
  for o in("learned+gen","learned","320","borrowed"):
    A=M["met"]["generated"].to_numpy()-M["met"][o].to_numpy();u,v=M["ms"]["generated"].to_numpy(),M["ms"][o].to_numpy();i=rng.integers(0,n,(5000,n))
    print(c,o,"met",(100*A.mean()).round(2),np.percentile(100*A[i].mean(1),[2.5,97.5]).round(2),"time",(u.mean()/v.mean()).round(2),np.percentile(u[i].mean(1)/v[i].mean(1),[2.5,97.5]).round(2))

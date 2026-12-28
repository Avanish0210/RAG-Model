"""E24 sensitivity analysis (index build settings, E19). Paired by tenant, 95% tenant bootstrap; all queries.

Moved from the analysis scratch script used for E24. Run from the c3 results folder's parent:
    python -m ragbench.c3_sensitivity
"""
from pathlib import Path
import pandas as pd, numpy as np

C3 = Path(__file__).resolve().parents[1] / "RAG-Research" / "results" / "c3"
runs={'arc10_base':'20261223-214133','arc10_B':'20261224-133019','arc10_A':'20261224-190535',
'arc12_base':'20261224-020715','arc12_B':'20261224-145008','arc12_A':'20261224-201403',
'nom10_base':'20261222-093508','nom10_B':'20261224-175946'}
D={k:pd.read_csv(C3 / d / 'per_query.csv') for k,d in runs.items()}
rng=np.random.default_rng(0)
def tm(df,s,b,col='recall@10'):
    x=df[(df.strategy==s)&(df.bucket==b)].groupby('tenant')[col].mean(); return x
def diff(a,c,s,b,col='recall@10'):
    x=tm(D[a],s,b,col); y=tm(D[c],s,b,col); t=x.index.intersection(y.index); d=(x[t]-y[t]).values
    bs=[d[rng.integers(0,len(d),len(d))].mean() for _ in range(5000)]
    return f"{y[t].mean():.3f}->{x[t].mean():.3f} d={d.mean():+.3f} [{np.percentile(bs,2.5):+.3f},{np.percentile(bs,97.5):+.3f}] n={len(t)}"
def main():
  for s,b in [('partition_default','1-10%'),('partition_default','>=10%'),('partition_default','0.1-1%'),('hnsw_strict_ef40','<0.1%'),('hnsw_strict_ef40','0.1-1%'),('hnsw_strict_ef40','1-10%'),('hnsw_strict_ef200','<0.1%'),('planner_default','0.1-1%'),('planner_default','1-10%'),('partial_default','1-10%')]:
    for base,new in [('arc10_base','arc10_B'),('arc12_base','arc12_B'),('arc10_base','arc10_A'),('arc12_base','arc12_A'),('nom10_base','nom10_B')]:
        try: print(s,b,new,diff(new,base,s,b))
        except Exception as e: print(s,b,new,'NA')
  # ndcg partition 1-10
  for base,new in [('arc10_base','arc10_B'),('arc12_base','arc12_B')]:
      print('ndcg part 1-10',new,diff(new,base,'partition_default','1-10%','ndcg@10'))



if __name__ == '__main__':
    main()

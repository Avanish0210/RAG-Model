# E49: third embedding model. Run from eval/. Embeds first (resumable), then 4 + 2 serial database runs.
set -e; L=RAG-Research/logs; M=sentence-transformers/msmarco-distilbert-cos-v5; PY=.venv/Scripts/python.exe; export HF_HUB_OFFLINE=1
$PY -u -m ragbench.calib_se embed --model $M > $L/marco_embed_se.log 2>&1; echo "sites embedded"
for z in 1.0 1.2; do for s in 1 2; do $PY -u -m ragbench.calib --seed $s --zipf $z --model $M --query-variant plain --max-queries 10000 --timing > $L/calib_marco_s${s}_z$z.log 2>&1; tail -n1 $L/calib_marco_s${s}_z$z.log; done; done
for s in 1 2; do $PY -u -m ragbench.calib_se run --seed $s --model $M --query-variant plain --timing > $L/calib_se_marco_s$s.log 2>&1; tail -n1 $L/calib_se_marco_s$s.log; done

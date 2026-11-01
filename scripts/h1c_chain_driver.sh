#!/bin/bash
# docs/60 H1c incremental chain four-arm formal driver.
# Seeds (registered, docs/60 §2): train 986000-986899 (TWF train lives only),
# target 988000-988899 (all arms, 900 per-seed paired worlds). n=900/arm,
# horizon 300, checkpoint v0.5, WM veto on. GPU2 single card (CUDA_VISIBLE_
# DEVICES=2), <=4 concurrent processes (stage 1: T + TW on GPU2, A' CPU-only).
set -e
cd ~/agi_viability
export PYTHONPATH=/home/debian/venv1cat/lib/python3.11/site-packages
export LD_LIBRARY_PATH=/home/debian/1cat-deps/lib:/usr/lib/llvm-14/lib
export CUDA_VISIBLE_DEVICES=2
PY=./venv_std/bin/python

echo "== stage 1: T / TW / A' x 900 target lives (988000-988899, parallel) =="
date -Is
$PY scripts/neval_h1c_chain_eval.py --arm t --seed-count 900 \
  --out results/h1c_chain_t --device cuda > results/h1c_chain_t_launch.log 2>&1 &
PID_T=$!
$PY scripts/neval_h1c_chain_eval.py --arm tw --seed-count 900 \
  --out results/h1c_chain_tw --device cuda > results/h1c_chain_tw_launch.log 2>&1 &
PID_TW=$!
$PY scripts/neval_h1c_chain_eval.py --arm aprime --seed-count 900 \
  --out results/h1c_chain_aprime > results/h1c_chain_aprime_launch.log 2>&1 &
PID_AP=$!
wait $PID_T $PID_TW $PID_AP
echo "== stage 1 done =="
date -Is

echo "== stage 2: TWF 900 training lives (986000-986899, t_mem behaviour) + atom mining =="
date -Is
$PY scripts/neval_h1c_chain_eval.py --arm twf --mode train --seed-count 900 \
  --out results/h1c_chain_twf/train --atoms-dir results/h1c_chain_atoms --device cuda \
  > results/h1c_chain_twf_train_launch.log 2>&1
echo "== stage 2 done =="
date -Is

echo "== stage 3: TWF 900 target lives (988000-988899, FEMA-rel veto) =="
$PY scripts/neval_h1c_chain_eval.py --arm twf --mode target --seed-count 900 \
  --out results/h1c_chain_twf/target --atoms-dir results/h1c_chain_atoms --device cuda \
  > results/h1c_chain_twf_target_launch.log 2>&1
echo "== stage 3 done =="
date -Is

echo "== stage 4: mechanical paired comparisons =="
$PY scripts/neval_h1c_compare.py --results-root results \
  --out results/h1c_chain_comparisons.json \
  > results/h1c_chain_compare_launch.log 2>&1
echo "== driver done =="
date -Is

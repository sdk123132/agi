"""docs/1082 offline diagnosis: does the certification predicate's runtime-context
injection break replayability (docs/930 D6)?

The certification predicates 认证IN/认证OUT (stage3c_predicates.py) read a runtime
global _CERT_CTX keyed by id(obs), NOT a pure function of the observation.  The
ChainLearner predicate contract (predicates.py:9) and offline-rejudge requirement
(docs/930 D6) demand predicates be pure functions of obs.  This script tests:

  (A) rebuild transitions from Stage4 logs (transitions_from_log, no world re-run);
  (B) fit a chain WITH certification vocabulary on fit transitions;
  (C) score the SAME chain on val transitions under two contexts:
      - clear_ctx: _CERT_CTX empty => 认证IN/OUT always False;
      - random_ctx: _CERT_CTX set to arbitrary claims per obs id;
      if scores differ => the predicate depends on external runtime state, so a
      third party rejudging offline cannot reproduce it => replay broken.
  (D) also report whether any cert claim entered the chain (C2 of 1081).

OFFLINE, zero new band/worlds.  Reads results/stage4_drift_2203500_20261113.json
and logs/stage4_2203500/life_*.jsonl.  src/ read-only.  Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import random
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import stage3c_predicates as SP  # noqa: E402
from viability_agi.chain import ChainLearner, score_chain, transitions_from_log  # noqa: E402

PREREG = ROOT / "docs" / ("1082_预注册_ chain_认证谓词可重放性诊断_运行时上下文缺陷论证_"
                          "纯离线零新带.md")
OUT = ROOT / "results" / "stage4_cert_replay_diag_20261113.json"
STAGE4 = ROOT / "results" / "stage4_drift_2203500_20261113.json"
LOG_DIR = ROOT / "logs" / "stage4_2203500"


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1082 on disk first"
    if not STAGE4.exists():
        print("INPUT MISSING", STAGE4)
        return 2
    t0 = time.time()
    s4 = json.loads(STAGE4.read_text(encoding="utf-8"))
    lives = s4["lives"]
    fit_logs = [l["log"] for l in lives if l["role"] == "fit"]
    val_logs = [l["log"] for l in lives if l["role"] == "validation"]

    vocab = SP.vocabulary_with_cert("full")

    # rebuild transitions from logs (no world re-run)
    fit_trans, val_trans = [], []
    for lg in fit_logs:
        fit_trans.extend(transitions_from_log(lg))
    for lg in val_logs:
        val_trans.extend(transitions_from_log(lg))

    # fit a chain with certification vocabulary (no runtime ctx => cert preds False)
    SP.clear_cert()
    learner = ChainLearner(vocabulary=vocab)
    for t in fit_trans:
        learner.observe_fit(t)
    learner.validation = list(val_trans)
    learner.revise()
    chain = learner.chain

    cert_claims = [c.id for c in chain.claims.values()
                   if any(w in ("认证IN", "认证OUT") for w in c.when)]

    # (C) score under clear context
    SP.clear_cert()
    score_clear = score_chain(chain, val_trans)

    # (C) score under random context (arbitrary claims per obs id)
    rng = random.Random(20261113)
    SP.clear_cert()
    for t in val_trans:
        SP.set_cert(t.pre, rng.choice(["in", "out", "amb"]))
    score_random = score_chain(chain, val_trans)

    # also: all-in context (extreme)
    SP.clear_cert()
    for t in val_trans:
        SP.set_cert(t.pre, "in")
    score_allin = score_chain(chain, val_trans)
    SP.clear_cert()

    def sig(sc):
        return (sc.correct, sc.errors, sc.coverage)

    replay_broken = (sig(score_clear) != sig(score_random)
                     or sig(score_clear) != sig(score_allin))

    # verdict tree (docs/1082 s3)
    if replay_broken:
        verdict = "cert_predicate_replay_broken"
    elif not cert_claims:
        verdict = "cert_predicate_inert_confirmed"
    else:
        verdict = "cert_predicate_inert_confirmed"

    payload = {"probe": "stage4_cert_replay_diag", "prereg": "docs/1082",
               "verdict": verdict, "verdict_tree": "docs/1082 s3 first match frozen",
               "offline": True, "new_band_consumed": 0, "new_worlds": 0,
               "src_modified": False,
               "n_fit_trans": len(fit_trans), "n_val_trans": len(val_trans),
               "chain_claims": len(chain.claims), "cert_claims": cert_claims,
               "score_clear_ctx": score_clear.to_dict(),
               "score_random_ctx": score_random.to_dict(),
               "score_allin_ctx": score_allin.to_dict(),
               "replay_broken": replay_broken,
               "argument": ("认证IN/OUT read runtime _CERT_CTX keyed by id(obs), not a "
                            "pure function of obs; violates predicates.py:9 contract "
                            "and docs/930 D6 offline-rejudge. Correct direction: "
                            "(a) geometric proxy predicate (pure obs fn, but truth "
                            "geometry not agent belief); (b) certification as support "
                            "anchor evidence not when-condition; (c) extend Observation "
                            "with cert field (src/ change, owner-gated)."),
               "seconds": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("fit_trans", len(fit_trans), "val_trans", len(val_trans))
    print("chain claims", len(chain.claims), "cert_claims", cert_claims)
    print("score clear:", score_clear.to_dict())
    print("score random:", score_random.to_dict())
    print("score allin:", score_allin.to_dict())
    print("replay_broken:", replay_broken)
    print("\nVERDICT:", verdict)
    print("wrote", OUT.name, f"({payload['seconds']}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
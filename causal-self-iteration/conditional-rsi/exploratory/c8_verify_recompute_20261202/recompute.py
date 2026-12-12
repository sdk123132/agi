import sys, json, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from conditional_receiver.experiment_c8 import build_result
from conditional_receiver.experiment_c8_replication import replicate
from conditional_receiver.experiment_c8_out_of_family import audit


def sha(payload):
    blob = (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


r1 = build_result()
r2 = build_result()
rep = replicate()
aud = audit()
print("run1==run2:", r1 == r2)
print("run1==replication:", r1 == rep)
print("main_sha:", sha(r1))
print("audit_sha:", sha(aud))
print("verdicts:", r1["branch_verdicts"], "| total_gain:", r1["total_gain"])
print("audit_verdict:", aud["verdict"])

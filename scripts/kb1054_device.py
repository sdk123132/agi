"""docs/1054 device constants: independent replication band for K_B=1.

The intervention device is kb1052_device.py VERBATIM (imported, not copied):
same KBTriggerAgent, same inherited _perceive/_trig_fire/clear_world_content,
same frozen-device SHA anchor.  Only the band layout constants differ
(docs/1054 s3).  No src/ change, no new mechanism.
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from kb1052_device import (  # noqa: E402,F401
    CELLS, DEVICE_SHA, FAMILIES, KB_ARMS, K_B_OF, KBTriggerAgent, V015,
    device_anchor_ok, fire_split, leak_check, run_life, sha256_file,
)
from multitrig1039_device import check_l3  # noqa: E402,F401

# ---- docs/1054 s3: single-segment layout, independent of band 5400000 --------
BAND = 5_500_000
STRIDE = 1500
N = 1500
CONSUMED_BLOCKS = ["5500000-5501499", "5501500-5502999", "5503000-5504499"]
STATIC_BAND = 5_504_500
STATIC_STRIDE = 200
STATIC_N = 200
STATIC_FAMILIES = ["source", "same_density"]
STATIC_CONSUMED = ["5504500-5504699"]
RESERVED_FREE = "5504700-5509999"

PREREG_NAME = ("1054_预注册_KB1独立带复现_新带5500000_n1500_两带确立判词树冻结.md")
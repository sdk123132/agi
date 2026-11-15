"""docs/1066 device constants: third arbitration band for K_B=1 short6.

The intervention device is kb1052_device.py VERBATIM (imported, not copied):
same KBTriggerAgent, same inherited _perceive/_trig_fire/clear_world_content,
same frozen-device SHA anchor.  Only the band layout constants differ
(docs/1066 s2).  No src/ change, no new mechanism.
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

# ---- docs/1066 s2: single-segment layout, independent of bands 5400000/5500000
BAND = 5_600_000
STRIDE = 1500
N = 1500
CONSUMED_BLOCKS = ["5600000-5601499", "5601500-5602999", "5603000-5604499"]
STATIC_BAND = 5_604_500
STATIC_STRIDE = 200
STATIC_N = 200
STATIC_FAMILIES = ["source", "same_density"]
STATIC_CONSUMED = ["5604500-5604699"]
RESERVED_FREE = "5604700-5609999"

PREREG_NAME = ("1066_预注册_KB1_short6第三带仲裁_新带5600000_n1500_三带判词树冻结.md")
"""One-shot: correct the stale gate record inside the docs_cursor line (line 4).

proc_191 was the PREVIOUS round's gate; this round's closing gate is proc_197
(6 green 4 red, tests PASS). Replace exactly that one substring, verify it
matched exactly once, leave everything else byte-identical.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
STATE = Path(__file__).resolve().parents[1] / "auto-state-agi.md"

OLD = ("**上轮干净门禁 proc_176 已补记 6 绿 4 红；本轮 proc_191 门禁已跑完 "
       "6 绿 4 红 tests PASS（1487/1488 未造成假红，纪律生效）**；本轮又写 "
       "1489/1490，收口须再跑门禁且期间不写 docs/。")
NEW = ("**上轮干净门禁 proc_176 已补记 6 绿 4 红；本轮收口门禁 proc_197 已跑完 "
       "6 绿 4 红、tests PASS、GATE_EXIT=1（4 红全是已知待 owner 项："
       "perturbations.py CRLF／axis-A anchor 词表／avoidable gaps／strict "
       "digests 级联，无新红）；全程未在门禁期间写 docs/，1486 纪律生效、"
       "test_x5 配对扫描未被打断**。")


def main():
    text = STATE.read_text(encoding="utf-8")
    n = text.count(OLD)
    if n != 1:
        print("MATCH_COUNT_UNEXPECTED", n)
        return 1
    STATE.write_text(text.replace(OLD, NEW), encoding="utf-8")
    print("docs_cursor gate record corrected; replaced", n, "occurrence")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""Design check: the four pre-data audits, as a lint over a pre-registration document.

Four failure modes this project actually hit, all of them before any data existed:

  MDE      a threshold that the design cannot resolve (docs/375: +5% = 1.1 lives)
  DIR      a criterion without a direction (docs/381 A3: any gap >= 0.10 passes)
  COND     a share/ratio quoted without its denominator condition (docs/383: 63% is
           conditional on rest_hold being an action)
  CONTROL  a control variable that is post-treatment (docs/383: controlling steps when
           steps are a mediator of energy)
  THEORY-ID a pre-registration at or after 749 that does not say, before the run, which
           theory prediction it bets on (docs/746 measured coverage 0.33 after the fact;
           docs/749 made the line a precondition, docs/750 §2 is template v4)

usage:
    python scripts/design_check.py docs/381_预注册_动作构成普查.md
    python scripts/design_check.py docs/*.md
exit code 0 if every document passes, 2 if any fails (so it can gate a commit).
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

try:  # Windows consoles are GBK; force utf-8 so arrows/minus signs print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def _load_unrecomputable() -> list[str]:
    """docs/828: the documents whose block vector was never stored.

    results/ is gitignored, so a fresh clone has no list; the three known numbers are the
    fallback rather than letting the rule silently switch itself off.
    """
    p = Path(__file__).resolve().parent.parent / "results" / "unrecomputable_blocks_20261120.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        nums = sorted({str(e["doc"]).rstrip("/").split("/")[-1] for e in data.get("entries", [])})
        if nums:
            return nums
    except Exception:
        pass
    return ["787", "791", "792"]


UNRECOMPUTABLE = _load_unrecomputable()


def _registry_symbols() -> set[str]:
    """docs/834: the symbols a document may declare on a `symbols:` line."""
    p = Path(__file__).resolve().parent.parent / "configs" / "symbol_registry.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        keys = set(data.get("symbols", {}))
        if keys:
            return keys
    except Exception:
        pass
    return {"g", "k", "m", "z", "tau", "sigma"}


SYMBOLS = _registry_symbols()
SYMBOL_ALIASES = {"τ": "tau", "σ": "sigma"}
FORMULA_HINTS = (r"Var\(", r"sqrt\(", r"SE\(")
MERGE_HINTS = (r"合并后的?\s*(delta|Δ)", r"pooled\s*(delta|Δ)",
               r"把[^。\n]{0,24}(delta|Δ)[^。\n]{0,12}合并", r"平均[^。\n]{0,12}(delta|Δ)")


def _registry_status() -> dict[str, str]:
    """docs/842: question_id -> status from the comparison registry."""
    p = Path(__file__).resolve().parent.parent / "results" / "comparison_registry_20261120.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        out = {}
        for e in data.get("entries_detail", []):
            out[e["question_id"]] = e.get("status", "")
        return out
    except Exception:
        return {}


REG_STATUS = _registry_status()


def _uses_symbols_as_variables(txt: str) -> bool:
    """A bare mention of `k bands` is prose; `k = 6` or `tau^2/k` is a formula."""
    if any(re.search(h, txt) for h in FORMULA_HINTS):
        return True
    for sym in ("g", "k", "m", "z"):
        if re.search(r"(?<![A-Za-z])%s\s*[=×*/^²]" % sym, txt):
            return True
    for sym in ("τ", "σ"):
        if re.search(r"%s\s*[=×*/^²]" % sym, txt):
            return True
    return False


def _symbols_line(txt: str):
    """Return (found, well_formed, keys)."""
    hit = re.search(r"^symbols:\s*(.+)$", txt, re.M)
    if not hit:
        return False, False, []
    parts = [p.strip() for p in re.split(r"[,，]", hit.group(1)) if p.strip()]
    if not parts or any("=" not in p for p in parts):
        return True, False, []
    return True, True, [p.split("=", 1)[0].strip() for p in parts]

FORBIDDEN_DIRECTION = [
    (r"CI\s*不含\s*0", "direction-blind: write 'lower bound > 0' (or 'upper bound < 0') instead"),
    (r"(?<![\w>])差\s*[≥>=]+\s*0?\.\d+", "direction-blind gap threshold: state which sign counts as support"),
    (r"差\s*[≥>=]+\s*\d", "direction-blind gap threshold"),
]
COND_PATTERNS = [
    (r"占\s*\d+(?:\.\d+)?\s*%", "percentage share: state the denominator/condition it is conditional on"),
    (r"\d+(?:\.\d+)?\s*%\s*的步", "share of steps: state the layer and the labelled coverage"),
]
CONTROL_PATTERNS = [
    (r"控制步数", "steps are post-treatment (energy -> death -> fewer steps); stratify on the prior energy scale instead"),
    (r"controlling for steps", "steps are post-treatment; use the pre-treatment variable"),
]

# docs/400: template v2. Two rules that only apply to NEW pre-registrations
# (number >= 401), so historical documents are not retro-flagged:
#   VOCAB  a doc that grants "显著优于" must also grant the negative words
#          (docs/391 dropped the negative column when transcribing the v7 table)
#   DOSE   a doc with device gates must state the expected dose first (F170)
PAIR_RULES = [
    (r"显著优于", r"显著劣于|显著更差",
     "VOCAB: one-sided verdict table; grant 显著劣于/显著更差 as well"),
    (r"装置门|G1", r"预期剂量",
     "DOSE: gate without an expected dose; measure it with a probe first"),
]
DOC_NO = re.compile(r"(\d+)")

# docs/749 | template v4.  From round 749 on a pre-registration must name its theory id
# BEFORE the run: `theory_id: P*` or `theory_id: none`.  An id attached after the fates are
# known is a choice, not evidence (746 §3; P6 is the counterexample - right number, wrong
# reason).  Documents <=748 are exempt so frozen conclusions are never retro-flagged, and the
# rule is deliberately narrow: it checks that the line exists and is well formed, not that the
# id exists in the ledger or that it matches the content.
THEORY_ID_CUTOFF = 749
THEORY_ID_ALLOWED = re.compile(r"(P[\w\-.]+|none)")
THEORY_ID_WHERE = "template v4: docs/750 §2"


def check(path: Path) -> list[tuple[str, str, int, str]]:
    txt = path.read_text(encoding="utf-8", errors="replace")
    lines = txt.splitlines()
    out = []
    has_mde = re.search(r"MDE", txt) is not None
    if not has_mde:
        out.append(("MDE", "no MDE statement: back-solve block count with scripts/power_check.py", 0, ""))
    m = DOC_NO.match(path.name)
    if m and int(m.group(1)) >= 401 and "预注册" in path.name:
        for need, also, why in PAIR_RULES:
            if re.search(need, txt) and not re.search(also, txt):
                out.append((why.split(":")[0], why, 0, ""))
    # docs/749: the theory id is a precondition, not an after-the-fact audit.
    if m and int(m.group(1)) >= THEORY_ID_CUTOFF and "预注册" in path.name:
        values = [line.split(":", 1)[1].strip() for line in lines
                  if line.strip().startswith("theory_id:")]
        if not values:
            out.append(("THEORY-ID",
                        "no `theory_id:` line; write `theory_id: P*` or `theory_id: none` "
                        "before the run (" + THEORY_ID_WHERE + ")", 0, ""))
        elif not any(THEORY_ID_ALLOWED.fullmatch(v) for v in values):
            out.append(("THEORY-ID",
                        "`theory_id:` must be `P*` or `none`; empty or TBD is not a "
                        "registration (" + THEORY_ID_WHERE + ")", 0, values[0][:40]))
    for i, line in enumerate(lines, 1):
        for pat, why in FORBIDDEN_DIRECTION:
            if re.search(pat, line):
                out.append(("DIR", why, i, line.strip()[:90]))
        for pat, why in COND_PATTERNS:
            if re.search(pat, line):
                out.append(("COND", why, i, line.strip()[:90]))
        for pat, why in CONTROL_PATTERNS:
            if re.search(pat, line, re.IGNORECASE):
                out.append(("CONTROL", why, i, line.strip()[:90]))
    # docs/409 | AL122-F181: the verdict vocabulary lives in v7 and nowhere else.
    # A document may USE a verdict word but must say where it came from, and may
    # not restate the table (four copies had already drifted apart).
    if m and int(m.group(1)) >= 409:
        words = ("显著优于", "显著劣于", "优于", "劣于", "低于可判门")
        if any(w in txt for w in words) and "policy_axisA_v7" not in txt:
            out.append(("VOCAB-SRC",
                        "verdict words without a reference to policy_axisA_v7#verdict_vocabulary",
                        0, ""))
        if re.search(r"^\|\s*条件\s*\|", txt, re.M) and "显著优于" in txt:
            out.append(("VOCAB-TABLE",
                        "do not restate the verdict table; reference v7 instead", 0, ""))
    # docs/421 | AL130: a grid reports cells side by side; that is a juxtaposition,
    # not a comparison. Any "A beats B" sentence needs the paired test.
    if m and int(m.group(1)) >= 421:
        if re.search(r"cell", txt, re.I) and re.search(r"最好|最优|优于|劣于|显著", txt) \
                and not re.search(r"配对|两样本|Welch|独立样本", txt):
            out.append(("GRID-PAIR",
                        "comparison without a difference+CI (paired or two-sample); "
                        "juxtaposed significance is not a comparison",
                        0, ""))
        hits = re.findall(r"显著优于|显著劣于|低于可判门", txt)
        if len(hits) >= 3 and "主 cell" not in txt and "主cell" not in txt:
            out.append(("GRID-MAIN",
                        "many verdict words without declaring the 主 cell", 0, ""))
    # docs/426 | AL134: stop asking a regex to tell an assertion from its denial.
    # From 427 on, a comparison line must carry a number or an explicit ⟦…⟧ tag;
    # the check is about FORM, not about meaning.
    if m and int(m.group(1)) >= 427:
        for i, line in enumerate(lines, 1):
            if re.search(r"优于|劣于|更好|更差|最好|最优", line) \
                    and "⟦" not in line and not re.search(r"\d", line):
                out.append(("CMP-TAG",
                            "comparison without a number or an inline ⟦…⟧ tag",
                            i, line.strip()[:90]))
    # docs/428 | docs/828: citing a document whose block vector is gone must carry the warning.
    # Only documents numbered 828 and later are judged: the historical ones are frozen and
    # would otherwise go red all at once, which would teach nothing.
    if m and int(m.group(1)) >= 828 and UNRECOMPUTABLE:
        cites = [n for n in UNRECOMPUTABLE if re.search(r"(?<!\d)%s(?!\d)" % n, txt)]
        words = ("中位数", "分位数", "最差块", "连续亏损")
        if cites and any(w in txt for w in words) and "不可复算" not in txt:
            out.append(("CITE-UNRECOMPUTABLE",
                        "cites docs/%s with a distribution claim; say `不可复算（块级向量未落盘）`"
                        % ",".join(cites), 0, ""))
    # docs/834: from 834 on, a document that uses a registered symbol as a variable must
    # declare it, because docs/827 lost a criterion to `g` meaning two different things.
    if m and int(m.group(1)) >= 834 and _uses_symbols_as_variables(txt):
        found, ok, keys = _symbols_line(txt)
        if not found:
            out.append(("SYMBOLS-LINE",
                        "uses registered symbols in a formula but carries no `symbols:` line "
                        "(see configs/symbol_registry.json)", 0, ""))
        elif not ok:
            out.append(("SYMBOLS-LINE",
                        "`symbols:` must be comma-separated key=definition pairs", 0, ""))
        else:
            bad = [k2 for k2 in keys if SYMBOL_ALIASES.get(k2, k2) not in SYMBOLS]
            if bad:
                out.append(("SYMBOLS-LINE",
                            "unknown key(s) in `symbols:`: " + ",".join(bad), 0, ""))
    # docs/842: a merged delta must name its question and that question must be poolable.
    # Today the registry has zero poolable questions, so this reads as"no merged delta at all".
    # 842 and 843 are the rule's own documents: they quote the patterns as examples, so they
    # are exempt by number (the same shape as the docs/820 legacy list - explicit, not a bypass).
    if (m and int(m.group(1)) >= 842 and int(m.group(1)) not in (842, 843)
            and any(re.search(h2, txt) for h2 in MERGE_HINTS)):
        ids = re.findall(r"Q\d_[a-z0-9_]+", txt)
        if not ids:
            out.append(("POOL-CITE",
                        "merged-delta claim without a question_id; name the Q*_id it mixes",
                        0, ""))
        else:
            bad = [i for i in ids if REG_STATUS.get(i) != "poolable"]
            if bad:
                out.append(("POOL-CITE",
                            "question(s) not poolable in the comparison registry: " + ",".join(bad),
                            0, ""))
    return out


def main() -> int:
    paths = [Path(a) for a in sys.argv[1:]]
    if not paths:
        print(__doc__)
        return 2
    total = 0
    for p in paths:
        for f in sorted(p.parent.glob(p.name)):
            issues = check(f)
            total += len(issues)
            print(f"{'PASS' if not issues else 'FAIL'}  {f.name}  ({len(issues)} issue(s))")
            for kind, why, ln, text in issues:
                print(f"   [{kind}] L{ln}: {why}")
                if text:
                    print(f"          > {text}")
    print(f"\n{total} issue(s) across {len(paths)} pattern(s)")
    return 0 if total == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())

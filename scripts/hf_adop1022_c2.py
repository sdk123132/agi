"""docs/1022 C2: prove CuriosityAgent pre-existing defaults are unchanged.

Compares the __init__ signature defaults of scripts/curiosity_exploration.py
between HEAD and the working tree (ast-based), lists every pre-existing
parameter with both defaults, and gates on:
  (1) every parameter present in BOTH versions has an identical default;
  (2) harvest_first (present in the working tree) defaults to False.
New parameters added by registered rounds (docs/1016-1021, all default-off)
are listed; their inertness is proven behaviorally by C0b (default v0.11
construction reproduces 3.0125 bit-exact).

Also captures `git status --short` and the full `git diff HEAD` for the file.
Writes results/hf_adop1022_c2.json and results/hf_adop1022_c2_git_diff.txt.
Run: .venv/Scripts/python.exe scripts/hf_adop1022_c2.py
"""
import ast, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = "scripts/curiosity_exploration.py"


def sig_defaults(source):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "CuriosityAgent":
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == "__init__":
                    args = item.args
                    names = [a.arg for a in args.args]
                    defaults = list(args.defaults)
                    # positional defaults align to the tail of names
                    out = {}
                    for nm, d in zip(names[-len(defaults):], defaults):
                        try:
                            out[nm] = ast.literal_eval(d)
                        except Exception:
                            out[nm] = ast.unparse(d)
                    return out
    raise RuntimeError("__init__ of CuriosityAgent not found")


def sh(cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          shell=True).stdout


def main():
    head_src = subprocess.run(
        ["git", "show", f"HEAD:{FILE}"], cwd=ROOT, capture_output=True,
        text=True, encoding="utf-8", errors="replace").stdout
    work_src = (ROOT / FILE).read_text(encoding="utf-8")
    head_d, work_d = sig_defaults(head_src), sig_defaults(work_src)

    common, changed = [], []
    for k in head_d:
        rec = {"param": k, "head_default": repr(head_d[k]),
               "worktree_default": repr(work_d.get(k, "<absent>")),
               "unchanged": k in work_d and work_d[k] == head_d[k]}
        common.append(rec)
        if not rec["unchanged"]:
            changed.append(k)
    added = [{"param": k, "worktree_default": repr(work_d[k])}
             for k in work_d if k not in head_d]
    hf = next((a for a in added if a["param"] == "harvest_first"), None)
    hf_ok = hf is not None and hf["worktree_default"] == "False"

    status = sh("git status --short " + FILE).strip()
    diff = subprocess.run(["git", "diff", "HEAD", "--", FILE], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout
    (ROOT / "results/hf_adop1022_c2_git_diff.txt").write_text(
        f"$ git status --short {FILE}\n{status}\n\n"
        f"$ git diff HEAD -- {FILE}\n{diff}", encoding="utf-8")

    out = {
        "n_common_params": len(common),
        "n_changed_common": len(changed),
        "changed_params": changed,
        "common_params": common,
        "added_params": added,
        "harvest_first_default_False": hf_ok,
        "git_status_short": status,
        "diff_bytes": len(diff),
        "diff_artifact": "results/hf_adop1022_c2_git_diff.txt",
        "pass": (len(changed) == 0) and hf_ok,
    }
    dst = ROOT / "results/hf_adop1022_c2.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"-- C2: common={len(common)} changed={changed} "
          f"added={[a['param'] for a in added]} harvest_first_ok={hf_ok} "
          f"pass={out['pass']}")
    print("Saved ->", dst)
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

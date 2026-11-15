"""One-off pre-push audit for the owner-authorised GitHub backup (append-only).

Checks, read-only: how much would be committed, whether anything looks like a
credential, and whether any tracked file would be DELETED (owner said: do not
delete what is on GitHub).
"""
import re
import subprocess

r = subprocess.run(["git", "status", "--porcelain"], capture_output=True,
                   text=True, encoding="utf-8", errors="replace")
lines = [l for l in r.stdout.splitlines() if l.strip()]
untracked = [l[3:] for l in lines if l.startswith("??")]
modified = [l[3:] for l in lines if l[1] == "M" or l[0] == "M"]
deleted = [l for l in lines if l[1] == "D" or l[0] == "D"]
print("entries", len(lines), "| untracked", len(untracked),
      "| modified", len(modified), "| DELETED", len(deleted))
print("modified:", modified[:15])
if deleted:
    print("!! DELETIONS PRESENT:", deleted[:10])

pat = re.compile(r"(^|/)(\.env|\.netrc|\.npmrc|\.pypirc|id_rsa|id_ed25519|"
                 r"credentials?|secrets?|token|\.pem|\.key)(/|$|\.)", re.I)
sus = [p for p in untracked + modified if pat.search(p)]
print("credential-like paths:", sus[:10])

tops = {}
for p in untracked:
    t = p.split("/")[0].strip('"')
    tops[t] = tops.get(t, 0) + 1
print("untracked top-level:", sorted(tops.items(), key=lambda x: -x[1])[:12])

# would results/ or inbox/ leak in despite .gitignore?
leak = [p for p in untracked if p.startswith("results/") or p.startswith("inbox/")]
print("results/inbox leak:", len(leak))
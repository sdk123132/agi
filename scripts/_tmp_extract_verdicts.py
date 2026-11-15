import io, sys, re, glob
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
for f in sorted(glob.glob("inbox/glm_attack2_*.md")):
    txt = open(f, encoding="utf-8").read()
    name = f.split("/")[-1].replace("glm_attack2_", "").replace(".md", "")
    print("###", name)
    m = re.search(r"(一句话结论|最终判决|判决[：:]|VERDICT[：:]).{0,350}", txt, re.S)
    if m:
        print("  ", re.sub(r"\s+", " ", m.group(0))[:280])
    else:
        for l in txt.split("\n"):
            s = l.strip()
            if re.search(r"(判词|不可达|确立|否证|关闭|opened|refuted|established|no_room|not_established)", s) and 10 < len(s) < 200 and not s.startswith("gaps"):
                print("  ", s[:200])
                break
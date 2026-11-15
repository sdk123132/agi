from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1295'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1297', 1)
m = re.search(r'^docs_cursor: 1297.*$', t, re.M)
line = m.group(0)
newline = line + '；**1296+1297 = GLM attack2 H4独立核验V1_replicates（chain，G0 744行0失配+crosstab重算ttl3率全一致forage9.08%/move98.0%杀真+事实层大幅改善forage漏假→0/move杀真1283→15~18；scripts层演示非采纳升格归owner，杀真18vs15口径差异披露，cert小样本+不可判定=0装置属性）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1296 H4独立核验（scripts/h4_verify.py，离线crosstab重算+G0）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 00:2x（docs/1296/1297）：GLM H4边级依赖事实集独立核验V1_replicates（G0 744行0失配+ttl3率crosstab重算一致+事实层forage漏假→0/move杀真1283→15~18大幅改善；scripts层演示非采纳升格归owner）。GLM新产出H3H6（00:12）/H5 distinction（00:13）待核验。下一步可自主候选：①核验GLM H3H6/H5（新到，先核验再采纳1204范式）②headroom_noseal采纳呈owner（rank K1+复现成立）③判词树阈值修正（1283 v3.4）④no_seal推广其他词汇⑤H2独立带复现。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1H2H4重复攻坚（GLM靶点本循环只核验）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1297 running=无 next_chain updated')
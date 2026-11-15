from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1303'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1305', 1)
m = re.search(r'^docs_cursor: 1305.*$', t, re.M)
line = m.group(0)
newline = line + '；**1304+1305 = GLM attack2 H5独立核验V1_replicates（chain，逐命surv重算U阶梯base267/U1286+19/U2310+43/U3252−15全一致，corridor分量U3−U2=−58负；发现侧上界有限主通道节律承诺非知道得早；corridor除名+零回归天花板失效owner项；与H3H6交叉关闭corridor承诺序，funnel+corridor合并件不宜原规格推进）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1304 H5独立核验（scripts/h5_verify.py，离线逐命surv重算U阶梯）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 01:0x（docs/1304/1305）：GLM H5发现侧上界独立核验V1_replicates（U1+19/U2+43/U3−15，corridor分量−58负；构造性上界非可部署）。**H5+H3H6双重证据关闭corridor承诺序⇒funnel+corridor合并件不宜原规格推进（corridor除名+零回归天花板失效owner项）**。GLM H8（00:49本体论）待核验。下一步可自主候选：①核验GLM H8（00:49新到，本体论，H1–H8最后一份）②headroom_noseal采纳呈owner（rank K1+复现）③判词树阈值修正（1283 v3.4）④no_seal推广其他词汇⑤H2独立带复现。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1H2H3H4H5H6重复攻坚（GLM靶点本循环只核验）/吃完就走同规格承诺+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格合并件。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1305 running=无 next_chain updated')
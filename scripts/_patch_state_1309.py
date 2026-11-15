from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1307'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1309', 1)
m = re.search(r'^docs_cursor: 1309.*$', t, re.M)
line = m.group(0)
newline = line + '；**1308+1309 = 判词树阈值修正R1_replicated（chain制度补丁，1283v3.4应用，err_ok相对0.2×full_seal→跨臂noseal≤full_noseal，离线重判1285两带新R1旧R2，修正容易带band2266000 R3阈值假象与实质一致；不改1284/1285原文硬规则4，后续headroom_noseal预注册用新阈值）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1308 判词树阈值修正（scripts/verdict_tree_threshold_fix.py，离线重判1285）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 01:2x（docs/1308/1309）：判词树阈值修正R1（err_ok相对→跨臂noseal≤full_noseal，修正1285容易带R3假象，1283v3.4地板分支操作化，后续预注册用新阈值）。GLM H7仍在攻（外部PID前16核避让），LIT(00:59)待核验。下一步可自主候选：①核验GLM LIT（00:59文献）/H7（产出后）②headroom_noseal采纳呈owner（rank K1+复现+新阈值R1）③no_seal推广其他词汇（细化粮余+headroom联合是否使no_seal可行，用新阈值）④H2独立带复现⑤锚龄独立带复现（1217 94%须新带确立）。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1–H8重复攻坚/吃完就走+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格/容易带相对阈值（1309改跨臂）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1309 running=无 next_chain updated')
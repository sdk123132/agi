from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1299'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1301', 1)
m = re.search(r'^docs_cursor: 1301.*$', t, re.M)
line = m.group(0)
newline = line + '；**1300+1301 = GLM attack2 H3H6独立核验V1_replicates（chain，G0 2208/0+逐命重算net−526(−23.8pp)28块27负t−11.386回归628vs183全一致；吃完就走承诺机制成立但不付钱免费等待换付费移动docs/457同构，判负关闭本规格；corridor承诺序候选节律层判负⇒funnel+corridor合并件corridor附件须证明不同失败模式）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1300 H3H6独立核验（scripts/h36_verify.py，离线逐命重算+G0）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 00:4x（docs/1300/1301）：GLM H3H6节律层承诺独立核验V1_replicates（硬负结果net−526/−23.8pp/28块27负t−11.386完全可复现；机制成立但不付钱，判负关闭本规格）。**corridor承诺序候选节律层判负⇒主线funnel+corridor合并件（任务②）corridor附件须先声明与H3H6机制差异（勿重做同规格强制移动承诺）**。GLM H5正式报告（00:31）待核验。下一步可自主候选：①核验GLM H5（00:31新到，发现上界）②headroom_noseal采纳呈owner（rank K1+复现）③判词树阈值修正（1283 v3.4）④no_seal推广其他词汇⑤H2独立带复现。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1H2H3H4H6重复攻坚（GLM靶点本循环只核验）/吃完就走同规格承诺（H3H6判负关闭）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1301 running=无 next_chain updated')
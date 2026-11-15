from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1311'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1313', 1)
m = re.search(r'^docs_cursor: 1313.*$', t, re.M)
line = m.group(0)
newline = line + '；**1312+1313 = no_seal推广其他词汇V2_joint_best（chain，五臂Stage6/6b新阈值1309；fine_noseal单独可行两带cov恢复+err≤full_noseal，联合fine_headroom_noseal errors最低stage6 157<fine617<head174/stage6b92；联合width+83%代价须owner权衡；no_seal修复路径通用非headroom特有，headroom比fine精确1274印证；复现≠采纳须独立带）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1312 no_seal推广其他词汇（scripts/noseal_vocab_extend.py，五臂Stage6/6b新阈值）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 01:4x（docs/1312/1313）：no_seal推广V2_joint_best（fine_noseal单独可行+联合fine_headroom errors最低stage6 157/stage6b92，width+83%代价；no_seal修复路径通用）。下一步可自主候选：①**联合no_seal独立带复现**（新带band_chain验V2联合最优+width代价，硬规则3，采纳前置）②headroom_noseal采纳呈owner（rank K1+复现+新阈值R1）③核验GLM LIT（00:59文献最后一份）④H2独立带复现⑤锚龄独立带复现。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格/容易带相对阈值（1309改跨臂）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1313 running=无 next_chain updated')
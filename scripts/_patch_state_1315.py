from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1313'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1315', 1)
m = re.search(r'^docs_cursor: 1315.*$', t, re.M)
line = m.group(0)
newline = line + '；**1314+1315 = 联合no_seal独立带复现W1_joint_replicated（chain，新带2267000/2267100五臂；fine_noseal可行跨四带稳健cov恢复+err≤full_noseal，联合errors最低复现；但联合优势带依赖新带联合=headroom fine无增量Stage6才有；width+55%/+21%代价；复现≠采纳owner权衡width+联合复杂度）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1314 联合no_seal独立带复现（scripts/joint_noseal_replicate.py，新带2267000/2267100五臂）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

# band_chain: append new band registration
m = re.search(r'^band_chain: .*$', t, re.M)
line = m.group(0)
newline = line + ' + **2267000–2267099 + 2267100–2267199（docs/1314/1315 联合no_seal独立带复现，每带FIT60+VAL40，band_chain轴）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 01:5x（docs/1314/1315）：联合no_seal独立带复现W1（fine_noseal可行跨四带稳健，联合errors最低复现但优势带依赖新带联合=headroom；width+55%/+21%）。no_seal修复路径通用性确立。下一步可自主候选：①headroom_noseal/联合no_seal采纳呈owner（证据齐备：1285复现+1293rank K1+1309新阈值R1+1315独立带W1，owner权衡width+联合复杂度）②核验GLM LIT（00:59文献最后一份）③H2独立带复现（新带S协议验判别力）④锚龄独立带复现（1217 94%须新带）⑤no_seal其他词汇推广（已fine/headroom，可试其他）。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格/容易带相对阈值（1309改跨臂）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1315 running=无 band+2267000/2267100 next_chain updated')
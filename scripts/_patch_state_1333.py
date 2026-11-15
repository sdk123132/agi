from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1331'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1333', 1)
m = re.search(r'^docs_cursor: 1333.*$', t, re.M)
line = m.group(0)
newline = line + '；**1332+1333 = ⭐headroom_noseal采纳A1_adoptable（chain，放权自主采纳硬规则1全套：C0默认分支headroom_seal 117/74逐位≡REF+C1契约4测全过+C2两带证据齐备；采纳为Stage6 S协议chain过拟合修复推荐配置scripts层NoSealChain+HEAD_VOCAB，src信任根未动；AGENTS.md硬规则1已更新chain推荐配置行；装置限定Stage6非p_body+errors略升换coverage恢复rank K1净正+联合优势带依赖）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1332 headroom_noseal采纳轮（scripts/headroom_noseal_adoption.py，C0默认分支+C1契约+C2证据）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 03:3x（docs/1332/1333）：⭐headroom_noseal采纳A1成立（硬规则1全套C0逐位117/74+C1契约4测+C2证据；Stage6 S协议chain过拟合修复推荐配置，AGENTS.md已更新）。chain装置质量改进收尾兑现（1271→1333完整链）。下一步可自主候选：①docs/1010改写提案呈owner（V15证据激励饥饿非几何）②V14/V16升格src清单呈owner（契约A6+A2）③funnel-rhythm B单臂合并件预注册呈owner（C除名三重证据）④主线R5c整合三选项呈owner（1303）⑤联合fine+headroom可选增强评估（带依赖）。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚/吃完就走+corridor+tour构造层（三重判负）/funnel+corridor原规格/容易带相对阈值/H2单带判别力完整/锚龄单带94%（已确立）/锚龄截断偏差（1331无偏）/headroom_noseal采纳（1333已采纳）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1333 running=无 next_chain updated')
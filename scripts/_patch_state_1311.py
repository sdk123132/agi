from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1309'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1311', 1)
m = re.search(r'^docs_cursor: 1311.*$', t, re.M)
line = m.group(0)
newline = line + '；**1310+1311 = GLM attack2 H7独立核验V1_replicates（chain，重跑60KEY行逐位一致+不变量全过G1256/256/G3viol0/G5B1零/G60/9167；r-free(b⁺)层理论命题+toy几何非仓库世界，前沿宽度w唯一通货，E-H7-2世界装置升级owner项）。⭐GLM H1–H8全部独立核验V1完成（H11287/H21289/H3H61301/H41297/H51305/H71311/H81307），均scripts层演示非采纳升格归owner；LIT文献待核验**'
t = t.replace(line, newline, 1)

old_run = 'running: 1310 H7独立核验（scripts/h7_verify.py，重跑自包含演示比对KEY行不写inbox）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 01:3x（docs/1310/1311）：GLM H7独立核验V1（重跑60KEY行逐位一致）。⭐GLM H1–H8全部独立核验V1完成（里程碑），均scripts层演示非采纳升格归owner。下一步可自主候选：①核验GLM LIT（00:59文献报告，H1–H8外最后一份）②headroom_noseal采纳呈owner（rank K1+复现+新阈值R1，证据齐备）③no_seal推广其他词汇（细化粮余+headroom联合，用新阈值）④H2独立带复现（新带S协议验判别力）⑤锚龄独立带复现（1217 94%须新带）。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格/容易带相对阈值（1309改跨臂）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1311 running=无 next_chain updated')
from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1325'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1327', 1)
m = re.search(r'^docs_cursor: 1327.*$', t, re.M)
line = m.group(0)
newline = line + '；**1326+1327 = 锚龄ttl3覆盖独立带复现V1_replicated（chain，新带2269000/2269100 D6/D6r；ge3_frac 0.8813/0.942均≥0.80，1217单带94%跨三带稳健88-94%；short_lt3残余6-12%ttl3不可达新鲜违例须事实层互补；A1跳过新带无archive+violations_sample截断口径；复现≠采纳）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1326 锚龄独立带复现（scripts/anchor_age_replicate.py，新带2269000/2269100 D6/D6r ge3）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^band_chain: .*$', t, re.M)
line = m.group(0)
newline = line + ' + **2269000–2269059 + 2269100–2269159（docs/1326/1327 锚龄独立带复现，每带60命/族×2族D6/D6r S/T，band_chain轴）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 03:0x（docs/1326/1327）：锚龄ttl3覆盖独立带复现V1（ge3跨三带88-94%稳健，ttl3兜底陈旧+事实层处理新鲜互补）。GLM全核验完成+chain审计字段确立。下一步可自主候选：①headroom_noseal/联合no_seal采纳呈owner（证据齐备1285+1293+1309+1315）②docs/1010改写提案呈owner（V15）③V14/V16升格src清单呈owner④全量违例锚龄去截断（1217§7.3待办，装置再升级）⑤主线R5c整合三选项呈owner。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序/funnel+corridor原规格/容易带相对阈值/H2单带判别力完整假设/锚龄单带94%假设（1327已独立带确立）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1327 running=无 band+2269000/2269100 next_chain updated')
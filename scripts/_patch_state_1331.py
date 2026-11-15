from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1329'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1331', 1)
m = re.search(r'^docs_cursor: 1331.*$', t, re.M)
line = m.group(0)
newline = line + '；**1330+1331 = 全量违例锚龄去截断F1_full_consistent（chain，复用2200040/2269000；全量ge3 0.9526/0.8986 vs截断0.9402/0.8813 diff+0.0124/+0.0173≤0.05截断无显著偏差偏早期；ttl3覆盖多数全量确立跨三带90-95%；1217§7.3待办闭合；short_lt3残余5-10%须事实层互补；A1行为不变）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1330 全量违例锚龄去截断（scripts/anchor_age_full.py，复用2200040/2269000全量ge3）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 03:2x（docs/1330/1331）：全量违例锚龄去截断F1（截断无显著偏差，ttl3覆盖多数全量确立跨三带90-95%，1217§7.3闭合）。chain审计字段完整确立。当前状态：GLM全核验完成+主线待owner+chain核验/复现/制度补丁/审计字段均完成，剩余多待owner决策。下一步可自主候选：①headroom_noseal/联合no_seal采纳呈owner（证据齐备1285+1293+1309+1315，chain装置质量改进）②docs/1010改写提案呈owner（V15）③V14/V16升格src清单呈owner④funnel-rhythm B单臂合并件预注册呈owner（C除名）⑤主线R5c整合三选项呈owner。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚/吃完就走+corridor+tour构造层（三重判负）/funnel+corridor原规格/容易带相对阈值/H2单带判别力完整/锚龄单带94%（已确立）/锚龄截断口径偏差（1331已验无偏）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1331 running=无 next_chain updated')
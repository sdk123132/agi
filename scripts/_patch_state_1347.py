from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1345'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1347', 1)
m = re.search(r'^docs_cursor: 1347.*$', t, re.M)
line = m.group(0)
newline = line + '；**1346+1347 = 研究状态收敛评估轮（两线综合只读纯文档，规则6诚实记录收敛对齐1202-1203先例；本会话1287-1345完成GLM全核验V1+headroom_noseal采纳+chain审计/提案/手稿/增强+主线R5c整合+合并件决议+V14V16升格清单；可自主铺量空间充分收窄，待owner决策6项升格src/耗带B单臂/R5c整合/1010改写/联合增强/门禁四红；非研究终止D6距离未闭合不称已实现；不铺量不刷文档待owner新指示或GLM新产出）**'
t = t.replace(line, newline, 1)

# update next_chain to reflect convergence
m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 04:3x（docs/1346/1347）：研究状态收敛评估轮（规则6）。可自主铺量空间充分收窄，本会话1287-1345已完成GLM全核验+chain采纳/审计/提案/手稿/增强+主线R5c整合+合并件决议+V14V16升格清单。**待owner决策6项**：①V14/V16升格src（1343）②funnel-rhythm B单臂耗带（1341）③R5c整合方案（1303/1339）④1010改写（1335）⑤联合fine增强启用（1345）⑥门禁四红处置。非研究终止（D6距离未闭合不称已实现）；不铺量不刷文档；待owner新指示或GLM新产出再推进。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1347 next_chain convergence (running stays 无)')
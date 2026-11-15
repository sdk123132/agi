from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1347'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1349', 1)
m = re.search(r'^docs_cursor: 1349.*$', t, re.M)
line = m.group(0)
newline = line + '；**1348+1349 = 三带定价触发滞后斜率S1_descriptive_done（chain任务④最后一项纯离线描述性；sparse_8捕获率斜率−0.087/D_trig−0.025/lag10收益−0.056每带三重递减，short6非单调；1050 underpowered限定不声称显著1/6排序概率；描述性非因果；任务④全收尾1010提案1335/anchor_age1217-1331/判词树1283-1309/三带斜率1349）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1348 三带定价触发滞后斜率（scripts/capdecl_slope.py，离线描述性斜率）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 04:4x（docs/1348/1349）：三带定价触发滞后斜率S1描述性完成（任务④最后一项，sparse_8三重递减斜率，1050 underpowered不声称显著）。**任务④全收尾**（1010重判提案1335/anchor_age字段1217+1327+1331/判词树模板1283+1309/三带斜率1349）。当前状态：GLM全核验+chain采纳/审计/提案/手稿/增强+主线R5c整合+合并件决议+V14V16升格清单+任务④全完成，可自主铺量空间充分收窄，核心决策待owner。下一步：①诚实记录收敛暂停铺量（规则6）②待owner决策6项或GLM新产出。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚/承诺序面C除名/funnel+corridor原规格/容易带相对阈值/H2单带判别力/锚龄单带94%/锚龄截断偏差/headroom_noseal采纳/1010几何必然/手稿v3骨架/R5c+KB朴素多继承/V14V16升格清单/联合增强普遍有效/三带斜率因果显著（1349描述性underpowered）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1349 running=无 next_chain updated')
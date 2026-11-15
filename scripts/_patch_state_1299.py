from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1297'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1299', 1)
m = re.search(r'^docs_cursor: 1299.*$', t, re.M)
line = m.group(0)
newline = line + '；**1298+1299 = R5c vs kb3 p_body配对比较C4_mixed（主线，复用1295两带960命三臂，零漂移drift0；band6400100 R5c倾向优pooled+22 CI排0/band6400200等价pooled−2 CI含0⇒R5c不严格优于kb3带依赖；R5c优于v015(1295)但非p_body最优，整合方向p_body保持kb3或验MRO组合或两装置各自推荐，比较≠采纳呈owner）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1298 R5c vs kb3配对比较（scripts/r5c_vs_kb3.py，960命三臂两带6400100/6400200）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_algorithm: .*$', t, re.M)
line = m.group(0)
prefix = 'next_algorithm: **⇒ 2026-11-15 00:3x（docs/1298/1299）：R5c vs kb3 p_body配对比较C4_mixed（R5c不严格优于kb3带依赖：band6400100倾向优/band6400200等价；零漂移drift0）。R5c跨装置鲁棒(优于v015无机制基线1295)但非p_body最优(kb3遗忘机制已捕获大部分增益)。整合方向呈owner：p_body保持kb3/验R5c+KBTrigger多继承MRO互补/两装置各自推荐不强行统一。下一步可自主候选（避开GLM H1–H8）：①**R5c+KBTrigger多继承组合验**（MRO，认证链+触发链是否互补，整合最后一块拼图）②funnel+corridor（待owner定义BA§5.2+V11§7.1）③纯离线重判（docs/1010/violating_anchor_age/三带定价滞后斜率）④核验GLM H3H6/H5（chain轮）。勿重做：换序族5变体/P3-lite/盲扫/tour内嵌/doomed餐剔除折价/argmax排序面/short6第四带/sparse_8观测触发器/p_body oracle口径有空间前置/世界指纹硬版本/广搜存活增益变体（矿脉见底；R5c迁移与比较是已采纳实物验证非新变体）。**  '
newline = prefix + line[len('next_algorithm: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1299 running=无 next_algorithm updated')
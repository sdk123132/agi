from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1293'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1295', 1)
m = re.search(r'^docs_cursor: 1295.*$', t, re.M)
line = m.group(0)
newline = line + '；**1294+1295 = R5c六旗p_body效果独立带复现E1_gain_replicated（主线，两新带6400100/6400200四臂1280命，两带零回归mism0+两族两带配对alive差net+10~+17 CI全排0；1280装置限定补全R5c跨装置鲁棒；有空间构造性口径无oracle；R5c vs kb3优劣未判+效果≠采纳）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1294 R5c p_body效果独立带复现（scripts/r5c_pbody_effect.py，1280命四臂两带6400100/6400200）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

# band_algorithm: append new band registration at line end
m = re.search(r'^band_algorithm: .*$', t, re.M)
line = m.group(0)
newline = line + ' + **6400100–6400179 + 6400200–6400279（docs/1294/1295 R5c p_body效果独立带，每带80命/族×2族sparse_8/sparse_short6，band_algorithm轴）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_algorithm: .*$', t, re.M)
line = m.group(0)
prefix = 'next_algorithm: **⇒ 2026-11-15 00:1x（docs/1294/1295）：R5c六旗p_body效果E1_gain_replicated（两新带6400100/6400200两族两带net+10~+17 CI全排0+零回归mism0；1280装置限定补全，R5c跨装置鲁棒stage13+p_body均有效）。下一步可自主候选（按价值，避开GLM H1–H8）：①**R5c p_body采纳预注册**（效果E1已确立，采纳须硬规则1全套C0三锚点+默认分支+契约测试；但R5c vs kb3优劣未判，采纳为p_body基线须先验R5c≥kb3或明确共存）②R5c vs kb3配对比较（p_body装置R5c是否优于v0.16 K=3，决定整合方向）③R5c+KBTrigger多继承组合验（MRO）④funnel+corridor（待owner定义）⑤核验GLM H4（23:56新到，边级继承）/H3–H8。勿重做：换序族5变体/P3-lite/盲扫/tour内嵌/doomed餐剔除折价/argmax排序面/short6第四带/sparse_8观测触发器/p_body oracle口径有空间前置/世界指纹硬版本/广搜存活增益变体（矿脉见底；R5c迁移是已采纳实物跨装置验证非新变体）。**  '
newline = prefix + line[len('next_algorithm: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1295 running=无 band+6400100/6400200 next_algorithm updated')
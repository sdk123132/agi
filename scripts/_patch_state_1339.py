from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1337'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1339', 1)
m = re.search(r'^docs_cursor: 1339.*$', t, re.M)
line = m.group(0)
newline = line + '；**1338+1339 = R5c+KBTrigger多继承组合实测M2_combo_construct_fails（主线，复用6400100 240命；朴素多继承Combo构造失败CuriosityAgent不接受memory_reset_trigger 80/80；MRO双重冲突learn_step+init遮蔽，比1303预判M1退化更严重；组合须显式协调init+learn_step新机制设计；1303选项①两装置各自推荐证据增强；机制验证非增益整合呈owner）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1338 R5c+KBTrigger多继承组合实测（scripts/r5c_kb_combo.py，240命三臂6400100）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_algorithm: .*$', t, re.M)
line = m.group(0)
prefix = 'next_algorithm: **⇒ 2026-11-15 04:0x（docs/1338/1339）：R5c+KBTrigger组合实测M2（朴素多继承构造失败，MRO双重冲突，组合须新机制设计；1303选项①两装置各自推荐证据增强）。主线R5c整合证据链完整（1280采纳+1291可行性+1295效果+1299vs kb3+1303汇总+1339组合不可行）。下一步可自主候选：①funnel-rhythm B单臂合并件预注册呈owner（C除名三重证据H3H6/H5/V17）②V14/V16升格src清单呈owner③联合fine+headroom可选增强评估（带依赖）④诚实记录收敛暂停铺量（规则6，主线chain可自主空间已充分收窄剩余多待owner）。勿重做：换序族5变体/P3-lite/盲扫/tour内嵌/doomed餐剔除折价/argmax排序面/short6第四带/sparse_8观测触发器/p_body oracle口径有空间前置/世界指纹硬版本/广搜存活增益变体/R5c+KB朴素多继承（1339构造失败）。**  '
newline = prefix + line[len('next_algorithm: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1339 running=无 next_algorithm updated')
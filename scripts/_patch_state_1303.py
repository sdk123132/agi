from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1301'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1303', 1)
m = re.search(r'^docs_cursor: 1303.*$', t, re.M)
line = m.group(0)
newline = line + '；**1302+1303 = R5c跨装置整合证据汇总（主线纯文档收尾，整合1280stage13采纳+1291p_body可行性F2+1295效果E1+1299vs kb3 C4；R5c跨装置鲁棒但非p_body最优；MRO learn_step冲突组合须新机制设计；整合三选项呈owner建议选项1两装置各自推荐与AGENTS.md现状一致）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_algorithm: .*$', t, re.M)
line = m.group(0)
prefix = 'next_algorithm: **⇒ 2026-11-15 00:5x（docs/1302/1303）：R5c跨装置整合证据汇总完成（收尾兑现）。R5c跨装置鲁棒（1280stage13+1295p_body优于v015）但非p_body最优（1299vs kb3带依赖）；MRO learn_step冲突⇒组合须新机制设计（勿广搜约束下不贸然）。整合三选项呈owner，建议选项1两装置各自推荐（R5c=stage13/kb3=p_body，与AGENTS.md现状一致）。主线R5c收尾兑现完成，下一步可自主候选（避开GLM H1–H8）：①**纯离线重判/制度补丁**（violating_anchor_age字段诊断/三带合并定价滞后斜率，任务④）②funnel+corridor（待owner定义+H3H6 corridor判负交叉）③核验GLM H5（chain轮，00:31发现上界）④R5c+KBTrigger协调组合（须owner明确是否值得，MRO冲突+增量有限）。勿重做：换序族5变体/P3-lite/盲扫/tour内嵌/doomed餐剔除折价/argmax排序面/short6第四带/sparse_8观测触发器/p_body oracle口径有空间前置/世界指纹硬版本/广搜存活增益变体（矿脉见底）/吃完就走同规格承诺（H3H6判负）。**  '
newline = prefix + line[len('next_algorithm: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1303 next_algorithm updated (running stays 无, pure doc round)')
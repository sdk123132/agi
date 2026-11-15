from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

# cursor 1289 -> 1291
old_cur = 'docs_cursor: 1289'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1291', 1)
m = re.search(r'^docs_cursor: 1291.*$', t, re.M)
line = m.group(0)
newline = line + '；**1290+1291 = R5c六旗p_body迁移可行性F2_default_branch_equiv（主线，agent_override注入HazardFlagAgent接口兼容+r5c_off六旗全关certify=False vs v015逐位mism0默认分支不伤；存活点估计r5c 0.65/0.75>v015 0.35/0.55>kb3但20命子集非结论须独立带；整合≠简单叠加认证链vs触发链，不采纳）**'
t = t.replace(line, newline, 1)

# running reset (unique anchor with next line)
old_run = 'running: 1290 R5c六旗p_body迁移可行性（scripts/r5c_pbody_feasibility.py，160命四臂）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

# next_algorithm: prepend new conclusion
m = re.search(r'^next_algorithm: .*$', t, re.M)
line = m.group(0)
prefix = 'next_algorithm: **⇒ 2026-11-14 23:5x（docs/1290/1291）：R5c六旗p_body迁移可行性F2成立（接口兼容+默认分支r5c_off≡v015逐位mism0；存活点估计r5c 0.65/0.75>v015/kb3但20命子集非结论）。下一步可自主候选（按价值，避开GLM H1–H8）：①**R5c p_body效果独立带复现**（新带band_algorithm轴80命/族×2带配对bootstrap CI验增益，硬规则3+有空间前置oracle−dflt≥5pp；可行性F2已成立，这是1280装置限定补全的关键一步）②R5c+KBTrigger多继承组合验（MRO，整合≠简单叠加）③funnel+corridor合并件（待owner明确BA§5.2+V11§7.1定义）④纯离线重判（docs/1010/violating_anchor_age/三带定价滞后斜率）⑤核验GLM H3–H8新产出。勿重做：换序族5变体/P3-lite/盲扫/tour内嵌/doomed餐剔除折价/argmax排序面/short6第四带/sparse_8观测触发器/p_body oracle口径有空间前置/世界指纹硬版本/广搜存活增益变体（矿脉见底）。**  '
newline = prefix + line[len('next_algorithm: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1291 running=无 next_algorithm updated')
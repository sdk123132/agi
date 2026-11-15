from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1343'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1345', 1)
m = re.search(r'^docs_cursor: 1345.*$', t, re.M)
line = m.group(0)
newline = line + '；**1344+1345 = 联合fine+headroom no_seal增强评估E3_mixed（chain，新带2270100/2270200；2270100联合增强−16+width更紧/2270200中性0；跨六带汇总联合增量2/6带有Stage6/2270100其余4无⇒联合fine非普遍有效是世界结构条件依赖可选增强；headroom_noseal基础稳健1333采纳，联合fine可选owner权衡复杂度vs偶发增量）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1344 联合no_seal增强评估（scripts/joint_noseal_enhance.py，新带2270100/2270200三臂）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^band_chain: .*$', t, re.M)
line = m.group(0)
newline = line + ' + **2270100–2270159 + 2270200–2270259（docs/1344/1345 联合no_seal增强评估，每带60命/族×2族三臂S/T，band_chain轴）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 04:3x（docs/1344/1345）：联合no_seal增强评估E3（联合fine增量2/6带，世界结构条件依赖可选增强；headroom_noseal基础稳健）。chain装置质量改进完整收尾（1271→1345：headroom根因→coverage洞→noseal修复→采纳→联合增强条件）。当前状态：GLM全核验+chain采纳/审计/提案/手稿/增强+主线R5c整合+合并件决议+V14V16升格清单均完成，可自主铺量空间已充分收窄，核心决策待owner。下一步：①诚实记录收敛暂停铺量（规则6，剩余核心决策升格/耗带/整合待owner，不刷文档）②待owner新指示或GLM新产出。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚/承诺序面C除名/funnel+corridor原规格/容易带相对阈值/H2单带判别力/锚龄单带94%/锚龄截断偏差/headroom_noseal采纳/1010几何必然/手稿v3骨架/R5c+KB朴素多继承/V14V16升格清单/联合增强普遍有效假设（1345带依赖2/6）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1345 running=无 band+2270100/2270200 next_chain updated')
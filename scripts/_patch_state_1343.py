from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1341'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1343', 1)
m = re.search(r'^docs_cursor: 1343.*$', t, re.M)
line = m.group(0)
newline = line + '；**1342+1343 = V14/V16升格src技术清单呈owner（chain纯文档北极星落地准备；7升格项(a)/(c)腿+F1修法+域章合流+可观测时钟+A6分支序+A2单源，硬规则1全套默认关flag+契约+默认分支逐位+零漂移+冻结哈希；D6距离10项仍声明不称真因果RSI已实现；镜像非src须忠实移植；不代签升格须owner直接指示）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 04:2x（docs/1342/1343）：V14/V16升格src技术清单呈owner（7升格项+硬规则1+D6距离10项，北极星落地准备）。当前状态：GLM全核验+headroom_noseal采纳+chain审计字段+1010提案+手稿v3整合+主线R5c整合证据链+合并件决议+V14/V16升格清单均完成，可自主铺量空间已充分收窄，核心决策（升格/耗带/整合）待owner。下一步可自主候选：①联合fine+headroom可选增强评估（带依赖1315，chain装置质量）②诚实记录收敛暂停铺量（规则6，剩余核心决策待owner，不刷文档）。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚/吃完就走+corridor+tour构造层（C除名）/funnel+corridor原规格（1341决议）/容易带相对阈值/H2单带判别力完整/锚龄单带94%/锚龄截断偏差/headroom_noseal采纳/1010几何必然强主张/手稿v3骨架/R5c+KB朴素多继承（1339失败）/V14V16升格清单（1343已呈owner）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1343 next_chain updated (running stays 无)')
from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1339'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1341', 1)
m = re.search(r'^docs_cursor: 1341.*$', t, re.M)
line = m.group(0)
newline = line + '；**1340+1341 = funnel-rhythm合并件决议呈owner（chain任务②收尾纯文档；C臂除名三重证据H3H6−526/H5−58/V17−2承诺序面关闭，B单臂保留v0.15+罐节律承诺H5 U2+43/800构造性上界I1′footing非可部署；待owner决策耗带验B可部署形态+零回归判据修正天花板失效+不自主耗带；除名是序面非所有承诺B罐节律+24有效）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 04:1x（docs/1340/1341）：funnel-rhythm合并件决议呈owner（任务②收尾，C除名B单臂，三重证据）。当前状态：GLM全核验+headroom_noseal采纳+chain审计字段+1010提案+手稿v3整合+主线R5c整合证据链+合并件决议均完成，可自主铺量空间已充分收窄，核心决策待owner。下一步可自主候选：①V14/V16升格src清单呈owner（契约A6+A2，真因果RSI雏形+NFB定理）②联合fine+headroom可选增强评估（带依赖1315）③诚实记录收敛暂停铺量（规则6，剩余多待owner决策）。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚/吃完就走+corridor+tour构造层（三重判负C除名）/funnel+corridor原规格（1341决议C除名B单臂）/容易带相对阈值/H2单带判别力完整/锚龄单带94%/锚龄截断偏差/headroom_noseal采纳（已采纳）/1010几何必然强主张（1335提案）/手稿v3骨架（1337整合）/R5c+KB朴素多继承（1339构造失败）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1341 next_chain updated (running stays 无)')
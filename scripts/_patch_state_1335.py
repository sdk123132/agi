from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1333'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1335', 1)
m = re.search(r'^docs_cursor: 1335.*$', t, re.M)
line = m.group(0)
newline = line + '；**1334+1335 = docs/1010改写提案呈owner（chain纯文档，任务④1010重判收尾；精确口径区分r-pinned单咬[1010]vs r-free多咬[V15]，V15反证1321 V1：1紧括号流margin0.3806+SYN1 0.6995+激励饥饿503⇒推翻「n_cert_in≡0普遍几何恒等式」强主张非全盘，1010关闭判决装置口径保留；建议§5.1「几何必然」收窄为「该装置判据激励饥饿」；不改原文硬规则4呈owner拍板）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 03:4x（docs/1334/1335）：docs/1010改写提案呈owner（精确口径区分，推翻普遍几何恒等式强主张非全盘，关闭判决保留；任务④1010重判收尾）。当前状态：GLM全核验+headroom_noseal采纳+chain审计字段+1010提案均完成，剩余多待owner决策。下一步可自主候选：①V14/V16升格src清单呈owner（契约A6+A2，真因果RSI雏形+ NFB定理）②funnel-rhythm B单臂合并件预注册呈owner（C除名三重证据H3H6/H5/V17）③主线R5c整合三选项呈owner（1303）④联合fine+headroom可选增强评估（带依赖）⑤手稿v3相关工作骨架整合（LIT 1325证据）。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚/吃完就走+corridor+tour构造层（三重判负）/funnel+corridor原规格/容易带相对阈值/H2单带判别力完整/锚龄单带94%（已确立）/锚龄截断偏差（1331无偏）/headroom_noseal采纳（1333已采纳）/1010几何必然强主张（1335提案收窄）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1335 next_chain updated (running stays 无)')
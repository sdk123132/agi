from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1323'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1325', 1)
m = re.search(r'^docs_cursor: 1325.*$', t, re.M)
line = m.group(0)
newline = line + '；**1324+1325 = GLM LIT文献独立核验V1_replicates（chain，WebFetch核DGM2505.22954哲学支点引句proving impossible/empirically validates+H1 2607.24300 SEAL+H2 2604.20728 shielding三条abs题录引句全属实；DGM分叉锚点属实北极星文献依据；abs级非全文+H7占位未核+OpenReview decision未核+2309.05999搜索级待owner终核）。⭐GLM通宵全部产出独立核验完成（H1–H8+V14/V15/V16+LIT全V1，均scripts/inbox演示非采纳升格归owner）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 02:5x（docs/1324/1325）：GLM LIT文献核验V1（DGM分叉锚点属实）。⭐GLM通宵全部产出独立核验完成（H1–H8+V14/V15/V16+LIT全V1）——核验阶段收尾，后续待owner决策（采纳/升格）或新方向。下一步可自主候选：①headroom_noseal/联合no_seal采纳呈owner（证据齐备1285+1293+1309+1315，chain装置质量改进可自主采纳但width代价owner权衡）②docs/1010改写提案呈owner（V15证据激励饥饿非几何）③V14/V16升格src清单呈owner（契约测试A6+A2）④锚龄独立带复现（1217 94%须新带）⑤主线R5c整合三选项呈owner（1303）。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序/funnel+corridor原规格/容易带相对阈值/H2单带判别力完整假设。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1325 next_chain updated (running stays 无)')
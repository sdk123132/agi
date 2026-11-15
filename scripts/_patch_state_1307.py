from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1305'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1307', 1)
m = re.search(r'^docs_cursor: 1307.*$', t, re.M)
line = m.group(0)
newline = line + '；**1306+1307 = GLM attack2 H8独立核验V1_replicates（chain，import detector重判9/9全过match_reg一致，三病理RED1010恒假/1066不可达/994恒真+两健康GREEN+出射程AMBER；本仓库判据类检测器原型非通用，信任schema域模型provenance人工核对不撤，与1283v3.4互补人工制度+机器自动门，scripts层非采纳）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1306 H8独立核验（scripts/h8_verify.py，import detector重判9cases不写inbox）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 01:1x（docs/1306/1307）：GLM H8判据病理检测器独立核验V1_replicates（9/9重判全过；本仓库判据类原型非通用，与1283v3.4互补）。**GLM H1–H8核验进度：H1(1287)/H2(1289)/H3H6(1301)/H4(1297)/H5(1305)/H8(1307)已核验V1，H7待查（可能未单独产出），LIT文献报告(00:59)待核验**。下一步可自主候选：①核验GLM LIT（00:59文献）/查H7②headroom_noseal采纳呈owner（rank K1+复现）③判词树阈值修正（1283 v3.4）④no_seal推广其他词汇⑤H2独立带复现。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1–H8重复攻坚（GLM靶点本循环只核验）/吃完就走+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1307 running=无 next_chain updated')
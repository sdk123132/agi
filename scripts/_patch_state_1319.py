from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1317'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1319', 1)
m = re.search(r'^docs_cursor: 1319.*$', t, re.M)
line = m.group(0)
newline = line + '；**1318+1319 = GLM V14真因果RSI最小闭环独立核验V1_replicates（chain，import loop_lib重跑D4硬门R1 fp5收敛probe6/6+R2 content_cycle振荡+四不变量自检全绿；H1周期2振荡由构造消掉域章复用+事实逐域验证；玩具镜像非src22条差异11+R3窗失配不收敛有界churn+D6距离10项声明+演示非采纳；判据口径修正content_cycle非state_period v1误判V3自我披露）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1318 V14闭环独立核验（scripts/v14_verify.py，import loop_lib重跑D4+自检journal到logs）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 02:2x（docs/1318/1319）：GLM V14真因果RSI最小闭环独立核验V1（D4硬门H1振荡由构造消掉，四不变量机器可验检查；玩具镜像非src，与北极星关联但D6距离10项仍声明）。下一步可自主候选：①headroom_noseal/联合no_seal采纳呈owner（证据齐备1285+1293+1309+1315）②核验GLM LIT（00:59文献最后一份）③锚龄独立带复现（1217 94%须新带）④V14升格src清单呈owner（D6距离表+四不变量机器检查，须owner）⑤no_seal其他词汇推广。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格/容易带相对阈值（1309改跨臂）/H2单带判别力完整假设（1317新带过杀否证）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1319 running=无 next_chain updated')
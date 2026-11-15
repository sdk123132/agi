from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1315'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1317', 1)
m = re.search(r'^docs_cursor: 1317.*$', t, re.M)
line = m.group(0)
newline = line + '；**1316+1317 = H2使用时检查独立带复现H3_not_replicated（chain，新带2268000/2268100；放行全正确ON used wrong0跨三带稳健，但降级全错否未复现新带down_wrong_rate0.857/0.833各1真主张过杀vs1289单带1.0；硬规则3必要性再验证单带脆弱正结果；完整判据不满足H2不采纳；放行全正确是机制必然降级全错否非必然）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1316 H2独立带复现（scripts/h2_replicate.py，新带2268000/2268100 OFF/ON 800命）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^band_chain: .*$', t, re.M)
line = m.group(0)
newline = line + ' + **2268000–2268199 + 2268100–2268199（docs/1316/1317 H2独立带复现，每带100命/族×2族OFF/ON，band_chain轴）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 02:0x（docs/1316/1317）：H2独立带复现H3部分复现（放行全正确跨三带稳健，降级全错否新带过杀0.857/0.833⇒完整判据不满足H2不采纳；硬规则3必要性）。下一步可自主候选：①headroom_noseal/联合no_seal采纳呈owner（证据齐备1285+1293+1309+1315）②核验GLM LIT（00:59文献最后一份）③锚龄独立带复现（1217 94%须新带）④H2降级判据修正新预注册（若owner欲放宽down_wrong_rate须新预注册不自主改）⑤no_seal其他词汇推广。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格/容易带相对阈值（1309改跨臂）/H2单带判别力完整假设（1317新带过杀否证）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1317 running=无 band+2268000/2268100 next_chain updated')
from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1319'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1321', 1)
m = re.search(r'^docs_cursor: 1321.*$', t, re.M)
line = m.group(0)
newline = line + '；**1320+1321 = GLM V15 E-H7-1真实流认证独立核验V1_replicates（chain，verify_cert重跑KEY逐位一致+kgrid/streams不变量全核过；主预言certified-IN=0以611/612成立但1反例w0.1346 margin0.3806 r-free认证；机理99.8%流激励饥饿非几何致残503精确空+SYN1 0.6995装置内可达；真实流非p_body+网格过近似+r-pinned代理+离线测量非采纳；docs/1010改写建议给owner硬规则4；SYN1字段路径修正自我披露）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1320 V15真实流认证独立核验（scripts/v15_verify.py，重跑verify_cert+核产物不变量）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 02:3x（docs/1320/1321）：GLM V15 E-H7-1真实流认证独立核验V1（主预言611/612但1反例，机理激励饥饿非几何致残；docs/1010改写建议给owner）。下一步可自主候选：①headroom_noseal/联合no_seal采纳呈owner（证据齐备1285+1293+1309+1315）②核验GLM LIT（00:59文献最后一份）③锚龄独立带复现（1217 94%须新带）④docs/1010改写提案呈owner（V15证据：激励饥饿非几何恒等式）⑤V14升格src清单呈owner。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格/容易带相对阈值（1309改跨臂）/H2单带判别力完整假设（1317新带过杀否证）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1321 running=无 next_chain updated')
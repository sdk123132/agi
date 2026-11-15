from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1321'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1323', 1)
m = re.search(r'^docs_cursor: 1323.*$', t, re.M)
line = m.group(0)
newline = line + '；**1322+1323 = GLM V16 NFB不误拦定理独立核验V1_replicates（chain，monkeypatch OUT重跑enum E1–E8全8/8+CE1 3219/75000翻转4.29%tol0+CE8b哈希8种子全等逐位一致；NFB-F确定性可判定域六前提最小性反例；scripts镜像非src机器检验定理升格须契约测试A6+A2，L3密码学假设，CE构造反例自然流未测，B2与H4差≤9；核验确认反例实测非定理证明；残余F类move14.75%）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1322 V16 NFB定理独立核验（scripts/v16_verify.py，monkeypatch OUT重跑enum比对8/8）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 02:4x（docs/1322/1323）：GLM V16 NFB不误拦定理独立核验V1（枚举8/8反例可复现，NFB-F确定性可判定域；scripts镜像非src机器检验，可证明北极星理论件）。下一步可自主候选：①headroom_noseal/联合no_seal采纳呈owner（证据齐备1285+1293+1309+1315）②核验GLM LIT（00:59文献最后一份）③锚龄独立带复现（1217 94%须新带）④docs/1010改写提案呈owner（V15证据）⑤V14/V16升格src清单呈owner（契约测试A6+A2）。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序（H3H6/H5判负）/funnel+corridor原规格/容易带相对阈值（1309改跨臂）/H2单带判别力完整假设（1317新带过杀否证）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1323 running=无 next_chain updated')
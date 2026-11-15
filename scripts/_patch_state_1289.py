from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

# cursor 1287 -> 1289 (unique anchor: the docs_cursor line start, colon format)
old_cur = 'docs_cursor: 1287'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1289', 1)
m = re.search(r'^docs_cursor: 1289.*$', t, re.M)
line = m.group(0)
newline = line + '；**1288+1289 = GLM attack2 H2独立核验V1_replicates（chain，判别力重算OFF86→ON0/down全错否与GLM逐位一致+G0子集40命mism0默认分支不伤；单带无独立复现不采纳，E2字面W3分解W1可观测规则全过phase_seal调度时钟语义）**'
t = t.replace(line, newline, 1)

# running reset (unique anchor)
old_run = 'running: 1288 H2独立核验（scripts/h2_verify.py，审计重算+G0子集40命）'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无', 1)

# next_chain: prepend new conclusion at the line start marker (colon format)
m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-14 23:3x（docs/1288/1289）：GLM H2使用时检查独立核验V1_replicates（判别力OFF hyb_ref86→ON0/down5全错否、ttl_only35→0/down4，G0子集40命mism0；单带2200300无独立复现⇒不采纳不升级，headline限带内判别；E2分解可观测规则W1/phase_seal调度时钟W3）。下一步候选：①H2独立带复现（新带S协议日志验判别力，硬规则3）②headroom_noseal采纳评估（1285独立带复现已成立，owner权衡errors略升换coverage恢复）③判词树阈值修正（1283 v3.4应用，err_ok改绝对阈值避免容易带相对阈值失效）④no_seal推广其他词汇。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1289 running=无 next_chain updated')
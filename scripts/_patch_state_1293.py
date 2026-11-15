from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1291'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1293', 1)
m = re.search(r'^docs_cursor: 1293.*$', t, re.M)
line = m.group(0)
newline = line + '；**1292+1293 = headroom_noseal rank评估K1_noseal_rank_better（chain，离线四带Score.rank四带noseal均严格优于seal，correct领先+1207/+35/+36/+10超过errors略升代价；forage+全局两口径同结论；技术证据齐备但采纳须owner价值权衡errors绝对代价+装置限定，本轮不自主采纳）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1292 headroom_noseal rank评估（scripts/headroom_noseal_rank.py，离线四带）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-14 23:5x（docs/1292/1293）：headroom_noseal rank评估K1_noseal_rank_better（四带Score.rank noseal均严格优seal，correct领先增益>errors略升代价；forage+全局同结论）。采纳技术证据齐备（1285独立带复现+1293 rank四带优），但采纳须owner价值权衡（errors绝对代价+装置限定Stage6 S协议）⇒呈owner决策。下一步可自主候选：①**headroom_noseal采纳呈owner**（rank K1+复现成立，owner权衡errors略升换coverage恢复，放权下可自主采纳但1285标注owner价值权衡项尊重该标注）②判词树阈值修正（1283 v3.4应用，err_ok改绝对阈值或比full_noseal低，避免容易带相对阈值失效）③no_seal推广其他词汇（细化粮余+headroom联合是否也使no_seal可行）④H2独立带复现（新带S协议验判别力）⑤核验GLM H3–H8。勿重做：静态guard修seal(1245+1249+1255)/shadow离线三轮装置障碍(1269/1273/1276)/no_seal必然errors高(1282+1285否证)。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1293 running=无 next_chain updated')
from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

# cursor stays 1347 (no new docs this round, rule 6 no padding)
assert 'docs_cursor: 1347' in t

# prepend convergence-check note to next_chain (lightweight, no new doc)
m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 04:2x（收敛核查轮，规则6，零新docs零实验）：开工核验无owner新指示/无GLM新产出（最新V17 02:50，04:00后无新inbox产物）/无新可自主实质方向。维持1346/1347收敛判断：可自主铺量空间充分收窄，待owner决策6项（V14V16升格src/funnel-rhythm B耗带/R5c整合/1010改写/联合增强/门禁四红）。不铺量不刷文档不凑轮次；待owner新指示或GLM新产出再推进。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: convergence check note added, cursor stays 1347, no new docs (rule 6)')
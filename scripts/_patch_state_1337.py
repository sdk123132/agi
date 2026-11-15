from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1335'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1337', 1)
m = re.search(r'^docs_cursor: 1337.*$', t, re.M)
line = m.group(0)
newline = line + '；**1336+1337 = 手稿v3相关工作骨架整合（chain纯文档论文撰写，LIT五节§2.5–2.9+主贡献三句式按最新证据层级更新：其一可证明理解自身+V16NFB scripts镜像/V14玩具/headroom采纳Stage6限定，其二为生存负责+承诺序面三重关闭负结果，其三跨世界有效期+H4/H2部分复现/锚龄全量/1010提案；三条警惕保留；不外发不改旧版硬规则4；证据层级严格不越边界）**'
t = t.replace(line, newline, 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 03:5x（docs/1336/1337）：手稿v3相关工作骨架整合完成（五节+三句式最新证据层级，论文撰写件不外发）。当前状态：GLM全核验+headroom_noseal采纳+chain审计字段+1010提案+手稿v3整合均完成，可自主铺量空间已充分收窄，剩余核心决策待owner。下一步可自主候选：①V14/V16升格src清单呈owner（契约A6+A2）②funnel-rhythm B单臂合并件预注册呈owner（C除名）③主线R5c整合三选项呈owner（1303）④联合fine+headroom可选增强评估（带依赖）⑤诚实记录收敛暂停铺量（规则6，剩余多待owner）。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚/吃完就走+corridor+tour构造层（三重判负）/funnel+corridor原规格/容易带相对阈值/H2单带判别力完整/锚龄单带94%/锚龄截断偏差/headroom_noseal采纳（已采纳）/1010几何必然强主张（1335提案）/手稿v3骨架（1337已整合）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1337 next_chain updated (running stays 无)')
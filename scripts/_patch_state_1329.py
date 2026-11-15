from pathlib import Path
import re
p = Path('auto-state-agi.md'); t = p.read_text(encoding='utf-8')

old_cur = 'docs_cursor: 1327'
assert t.count(old_cur) == 1, t.count(old_cur)
t = t.replace(old_cur, 'docs_cursor: 1329', 1)
m = re.search(r'^docs_cursor: 1329.*$', t, re.M)
line = m.group(0)
newline = line + '；**1328+1329 = GLM V17 tour离线门独立核验V1_replicates（chain，逐命重算surv base267/u2310/ctour308/chaos318+gate ctour vs u2 net−2 closures0 regress2 CI[−5,0]+机制pass-through583/redirect17+靶命关闭0全一致；C臂tour构造层关闭空转机制，死因序面NN回收4/8+认证窗口无账本峰值med−12；合并件C除名B单臂+43维持；H3H6/H5/V17三重证据关闭承诺序面；I1′footing非可部署）**'
t = t.replace(line, newline, 1)

old_run = 'running: 1328 V17 tour离线门独立核验（scripts/v17_verify.py，离线逐命surv重算gate）\nround_line:'
assert t.count(old_run) == 1
t = t.replace(old_run, 'running: 无\nround_line:', 1)

m = re.search(r'^next_chain: .*$', t, re.M)
line = m.group(0)
prefix = 'next_chain: **⇒ 2026-11-15 03:1x（docs/1328/1329）：GLM V17 tour离线门核验V1（C臂FAIL净−2空转，tour构造层关闭；H3H6/H5/V17三重证据关闭承诺序面，合并件C除名B单臂）。下一步可自主候选：①headroom_noseal/联合no_seal采纳呈owner（证据齐备1285+1293+1309+1315）②docs/1010改写提案呈owner（V15）③V14/V16升格src清单呈owner④funnel-rhythm B单臂合并件预注册呈owner（C除名，B+43维持）⑤全量违例锚龄去截断。勿重做：静态guard修seal/shadow离线三轮/H1–H8重复攻坚（全核验完成）/吃完就走+corridor承诺序+tour构造层（H3H6/H5/V17三重判负）/funnel+corridor原规格/容易带相对阈值/H2单带判别力完整假设/锚龄单带94%假设（1327已确立）。**  '
newline = prefix + line[len('next_chain: '):]
t = t.replace(line, newline, 1)

p.write_text(t, encoding='utf-8')
print('state patched: cursor=1329 running=无 next_chain updated')
"""docs/1402 wrap-up: prepend docs_cursor (history preserved)."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
p = R / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1402（**1401+1402 = 红队 §2 模糊／§3 对抗两章独立核验（chain，零新带零新世界零新命）判 **V1_all_consistent**；"
    "**至此红队报告全章覆盖**（§1→1391／§2§3→1402／§4→1378／§5.2 确认／**§5.3→1372 被否证**）⇒ **同一报告逐章可信度确实不同：五章成立一章被否，逐章核验纪律获完整验证**。"
    "**⭐附带收口：门禁可信读数取得（多轮悬置项结束）**——logs/gates_1400_stdout.txt（16:57 启动**静止工作区**，17:26 落盘）**6 绿 4 红**："
    "**tests PASS**／replay **400/400**／doc numbers ALL CONSISTENT／block vectors／symbols／**prereg criteria PASS（GREEN3 RED0，drift no，三病理仍全RED）**；"
    "四红全是已知待 owner 项（perturbations CRLF／axisA anchor 词表／avoidable gaps 历史缺口／strict digest 级联）⇒ **1398 快照修法生效**，且**证实上轮 tests 两项失败确为自污染**（静止工作区下 PASS）。"
    "**七项核验**：**真独立重算** C1 ADV **landed 42/cells 48/landed_no_alarm 42/cells_with_alarm 0**、C2 **sign_flip 4**、C5 **我独立算 flip_no_TOL=4/flip_TOL=0**；"
    "**内部自洽核验（未重放攻击，证据较弱）** C3 NaN/Inf 三档 crashed null+alarms 空+voids 4+nan_in_chain false、C4 宽20主张 accepted+[−10,10]+support_n 37+alarms 空、"
    "C6 伪造 journal verify 通过+late2 [3,2][2,1]→[0,0][0,0]+**状态指纹仍检出**、C7 strict rollback×2 无报警／nonstrict accept×2 被 inv4.leg_b_strict 抓。"
    "**⚠口径自纠第六次（我错不是红队错）**：首版 C5 我用「浮点值精确等于十进制 1.2」当判据算出 **5 次翻转**与红队 4 次不符；"
    "查实现后确认红队 `holds_noTOL` 是**区间包含 lo<=d<=hi（claim [−0.5,1.2]）不是等于真值**——`nextafter-1`=1.1999999999999997 **小于 1.2 但仍在区间内故不翻转**，我多算 1 次；"
    "**按正确口径（区间包含、相对首条路径计翻转）重算 8 条路径得 4/0 与红队完全一致**。"
    "**这是第六次「判据口径没对齐就下手」**（1376 恒保守扰动／1382 判据被平凡满足／1385 对照语义错位／1387 放宽同界当真值／1391 把存在主张当全称核／本轮）；"
    "**共同结构＝我用自己的判据去核别人的主张，却没先确认对方判据是什么**；已在脚本内显式写 criterion 与 self_correction 字段，两版产物均保留。"
    "**对北极星含义（限定内）**：C1（42/48 落地零报警）+1391 的 M6 共同说明**四不变量审「流程合法」而攻击者操纵流程输入** ⇒ 「可证明地理解自身」射程须收窄；"
    "**C6 威胁模型更高（需文件写权限）不得与观测级攻击混谈**，且**状态指纹未被骗说明 D4 双判据有冗余价值**；C4 退化主张入链属装置设计问题本轮只核读数不判设计。"
    "**限定须同引**：C3/C4/C6/C7 仅内部自洽未重放攻击；C1/C2 用产物 covered 字段攻击本身未重跑；威胁模型分层不得合并成一句「装置不健全」。"
    "**本轮严守 1398 流程规则**：门禁运行期间**零文件写入**（只读数据理解＋等待），门禁落盘后才写预注册与结果。"
    "零新带零新世界，results 只追加，inbox 零字节改动，未改 src／默认 flag／registered_*／既有编号原文。**授权**：owner 本会话直接放权「去做吧」。**前值 1400**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1400（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1400 -> 1402; history chars preserved:", len(old) - len("docs_cursor: "))
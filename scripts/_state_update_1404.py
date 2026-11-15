"""docs/1404 wrap-up: zero-drift check + prepend docs_cursor."""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[1]
mk = (R / "scripts" / "unrel_decoupling_recheck.py").read_text(encoding="utf-8")
mk = mk.replace("unrel_decoupling_recheck_1403.json", "unrel_decoupling_recheck_1403_rerun.json")
tmp = R / "scripts" / "_unrel_rerun_tmp.py"
tmp.write_text(mk, encoding="utf-8")
p = subprocess.run([str(R / ".venv" / "Scripts" / "python.exe"), str(tmp)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
a = json.loads((R / "results" / "unrel_decoupling_recheck_1403_v2.json").read_text(encoding="utf-8"))
b = json.loads((R / "results" / "unrel_decoupling_recheck_1403_rerun.json").read_text(encoding="utf-8"))
drift_ok = (a == b)
print("rerun exit", p.returncode, "ZERO_DRIFT", drift_ok)

NEW = (
    "docs_cursor: 1404（**1403+1404 = UNREL 解耦报告独立核验（chain，零新带零新世界零新命）判 **V1_all_confirmed**。"
    "**为何是真实欠账**：上轮宣布收敛后再扫 inbox，发现 **glm_unrel_report 与 glm_v3_core_material 在 docs/ 中零引用、从未核验**，"
    "而**手稿 v3 素材件已引用其数字**（29.62×／24.66×／8-of-9）⇒ 未核就被引用＝引用纪律风险，且它**直接回答 owner「这是不是因果推论」**。"
    "**五项全独立命中**：C1 玩具轨 D|f1 **0.427292**／M|f1 **0.014427**／M|f2 **0.017326**，压缩比 **29.6176×／24.6623×**（报告 29.62／24.66）；"
    "C2 真实流组合 **9**、DECOUPLED **8**；C3 所有 |M 系列重算 slope **全 0**；C4 p=0 对账 recon_all_ok **True**；C5 报告**自述语义限定并引 M6**。"
    "**方法**：斜率由**原始曲线均值点**（5 个 p）做**普通最小二乘独立重算，不采信自报 slope**，容差 1e-5；真实轨逐条命中无失配。"
    "**⚠第七次口径自纠（我错非报告错）**：首版判 V3_slope_refuted，5 个 BASE 系列「不符」——查明**产物根本没为 BASE 报 slope（reported=None）**，"
    "BASE 曲线恒 2.0 我算 slope 0.0 **完全正确**；**我把「对方没主张」判成「对方主张错了」**（制度补丁④，与 1391 同型）。"
    "修为无自报值记 not_reported 不计不符 ⇒ V1。**同类错误第七次**（1376/1382/1385/1387/1391/1402/本轮），共同结构＝**用自己的判据核别人主张却没先确认对方主张了什么**；两版产物均留。"
    "**⭐对北极星的精确界定**：UNREL 与 1391 的 M6 **完全自洽不矛盾**——M6 证「四不变量全绿而 probe 0/6」，UNREL 证「驱动者无法绕过检查」，"
    "**是同一枚硬币两面：流程被强制，语义未被保证** ⇒ **「可证明地理解自身」可证明的是「检查未被跳过」不是「结论正确」**。"
    "**引用纪律（对手稿直接影响）**：29.62×／24.66×／8-of-9 **本轮核验后可引**，但**须同引**玩具世界＋已消耗行重放非新生命实验、**解耦≠语义正确**（RED M6）、V16 NFB 为 scripts 镜像非 src；"
    "**核验通过不等于素材已采纳**，手稿定稿与投稿仍是 owner 决策。"
    "**限定**：真实轨是已消耗 H4 行重放不外推存活；玩具轨非仓库世界；零新带零新世界零新命。"
    f"**零漂移 {drift_ok}**；results 只追加，inbox 零字节改动，未改 src／默认 flag／registered_*／既有编号原文。"
    "**教训**：**宣布收敛前要扫 inbox 新材料**，不只看已做结论——上轮漏了这两份 14:08 落盘的报告。**授权**：owner 本会话直接放权「去做吧」。**前值 1402**（"
)

p2 = R / "auto-state-agi.md"
lines = p2.read_text(encoding="utf-8").split("\n")
idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1402（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p2.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1402 -> 1404; history chars preserved:", len(old) - len("docs_cursor: "))
# -*- coding: utf-8 -*-
"""_a3_caliber_asymmetry_check.py — A3 战线：对照口径不对齐批量检查器（一次性脚本）。

背景：主线循环自报五次同类错误（docs/1376/1382/1385/1387/1391，均为「对照口径
不对齐」家族：恒保守扰动／判据被平凡满足／对照语义错位／放宽同界当真值／把存在
主张当全称核）。owner 指令：把「对照臂是否承受基线不承受的自加约束」做成批量检
查器，扫全仓库对照实验，列出可疑轮次。

本检查器扫描 docs/[1300,1569]（含强制纳入的五个已知错误轮次），对每份对照类轮次：
  1) 抽取其引用的 results/*.json 产物；
  2) 从产物中挖掘：显式配置容器（fixed/config/params 等）、臂分组结构
     （variants/mutants/arms_pooled/rows 等）、base-vs-both / criterion-vs-truth
     配对度量、结构平凡承认标记；
  3) 跑 8 条规则（R1..R8，见下）。输出「可疑」而非「定罪」，每项带置信级：
     high=确有未声明不对称配置差/产物自含结构性平凡承认；
     medium=惰性配对/逃逸/守恒恒等/全称量词/无法判定；
     low=可能为声明维度或仅事后文本标记。

规则清单：
  R1 undeclared_arm_config_asymmetry —— 仅在产物的显式配置容器（fixed/config/
      params/cfg/settings/per_arm_config）里做臂间配置差集：对照/基线臂存在其他
      臂没有的键（自加约束），或仅在一臂出现的限制性取值，且键名未在本轮文档文本
      出现。→ high/medium/low。已知局限：本仓库多数产物只存臂级度量、不存逐臂
      配置（配置在运行脚本里），故 R1 覆盖面有限——这与 docs/869 预言的
      delta_definition 字段缺口同源，见报告。
  R2 escape_or_inert_marker —— 产物含 caught==false / inert_mutant / 顶层
      *_mutation_escaped / 「重算逃逸但轮次未自报逃逸」矛盾。→ high/medium
  R3 lazy_perturbation_identity —— 臂行与基线在共享度量键上全部相等，或行间
      全度量恒等簇（跳过声明惰性臂：锚点/N|/null/noop）。→ medium
  R4 trivial_guard_equality —— base/both 或 criterion/truth 配对中受保护度量
      恰好相等（判据「不增/≤」型被平凡满足）。→ low/medium（按文档是否含
      「不增/≤/判据」语言分级），按产物聚合。
  R5 structural_triviality_marker —— 产物字符串字段自含结构性平凡承认
      （identical to the criterion / by construction / logically implies /
      guaranteed, not measured / 恒保守 / 平凡满足）。→ high/medium
  R6 doc_text_self_correction —— 轮次文档文本自认口径类错误（事后标记，
      posthoc_only=True，不计入可疑置信级，只用于敏感性核算）。
  R7 universal_quantifier_criterion —— 判据对集合加全称量词（每个…必须）而
      上下文为红队/逃逸/变异主张（存在→全称错核）。→ medium
  R8 doc_text_arm_asymmetry —— 文档臂描述句不对称：某臂句含独有限制词
      （只/仅/不/无/禁/固定/锁定）而另一臂句无（可能为声明操纵，低置信）。
      → low

输出：inbox/night_20261117/a3_caliber_scan.json（结构化）+ stdout 摘要。
只读仓库（docs/results），唯一写入是上述输出 JSON。不改任何现有文件。

Run: .venv/Scripts/python.exe scripts/_a3_caliber_asymmetry_check.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
RESULTS = ROOT / "results"
OUT = ROOT / "inbox" / "night_20261117" / "a3_caliber_scan.json"

DOC_RANGE = (1300, 1569)
KNOWN_BAD = [1376, 1382, 1385, 1387, 1391]       # 五个已知错误轮次（敏感性验证集）
KNOWN_BAD_RELATED = [1384]                        # 1385 更正的对象，同错误链

ARTIFACT_SIZE_CAP = 10 * 1024 * 1024  # 10MB

# ---------- 文本模式 ----------

RE_COMPARE_DOC = re.compile(
    r"对照|比较|对比|两臂|三臂|四臂|六臂|各臂|臂A|臂B|arm|baseline|基线|配对|红队|"
    r"变异|mutation|公平|恒等|比错|口径不对齐|red.?team", re.IGNORECASE)

RE_RESULT_REF = re.compile(r"results/([A-Za-z0-9_][A-Za-z0-9_./\-]*\.json)")

RE_SNAKE_ID = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
RE_KV = re.compile(r"([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*[^,，、)\]}\"\s]+")

# 限制性取值（一臂独有即视为自加约束候选）
RESTRICTIVE_VALUES = {False, "false", "off", "none", "rest", "static", "disabled",
                      "null", "no", "stub", "noop", "frozen", "locked", "readonly"}
RESTRICTIVE_STR_SUBSTR = ("off", "none", "rest_only", "static", "disable", "frozen",
                          "forbid", "deny", "readonly", "noop")

# 角色识别（臂名/键名）
ROLE_CONTROL = re.compile(
    r"对照|control|ctrl|placebo|rest|random|shuffle|stub|inert|臂b|臂B|arm_b|组b|"
    r"w6_only|margin_only", re.IGNORECASE)
ROLE_BASELINE = re.compile(r"基线|baseline|base|ref|anchor|default|标准", re.IGNORECASE)
ROLE_DECLARED_INERT = re.compile(r"^N\||anchor|锚点|null|noop|惰性|inert", re.IGNORECASE)

# R5 产物结构性平凡承认标记
R5_MARKERS = [
    "identical to the criterion",
    "by construction",
    "logically implies",
    "guaranteed, not measured",
    "structurally impossible",
    "fp_rounding_impossible",
    "trivial_arm",
    "恒保守",
    "平凡满足",
    "平凡档",
    "恒真",
]
R5_STRONG = {"identical to the criterion", "logically implies", "guaranteed, not measured",
             "恒保守", "平凡满足", "by construction"}

# R6 文档自纠标记（事后）
R6_MARKERS = [
    "恒保守", "平凡满足", "对照语义错位", "语义错位", "拿错了对照", "比错对象",
    "判据过严", "放宽同界", "当真值", "全称核", "口径不对齐", "不公平对照",
    "恒等", "结构性无能", "构造保证", "逻辑必然", "假信号",
]

# R7 全称量词判据
RE_UNIVERSAL = re.compile(
    r"每个[^。；\n]{0,30}(?:必须|都须|都得|都必须)|(?:all|every)\s+\w+\s+must", re.IGNORECASE)

# R8 臂句限制词
ARM_SENT_SPLIT = re.compile(r"[。；;\n]|(?=臂[ABab]|对照臂|基线臂)")
ARM_NAME_RE = re.compile(r"(臂[ABab]|对照臂|基线臂|arm[_ ]?[ABab])", re.IGNORECASE)
ARM_RESTRICT_WORDS = ("只", "仅", "不用", "不做", "不接", "无", "禁", "固定", "锁定", "不开", "关")

# 度量键黑名单（R1/R3 用；R1 只看显式配置容器，此表主要防漏网）
METRIC_KEY_RE = re.compile(
    r"(n_lives|alive|meals|width|cert_|unsound|n_early|n_late|fired|probe_|blocked|"
    r"^n$|^r$|^k$|same|multi|agree|denominator|queries|sampled|skipped|excess|"
    r"witness|rate|count|total|mean|sum|frac|d_alive|flips|^ci$|ci_|veto|steps|"
    r"delta|band|seed|g0|drift|sha|tail|probes|alarms|correct|no_answer|wrong|"
    r"accepts|rollbacks|voids|uc_|verdict|elapsed|date|docs|pass|bad|checked|"
    r"obj|gain|budget|anchor|headroom|in_|fp_|fn_|coverage|survive|energy|"
    r"err|err_or|err_or_lower|benefit|hit|miss|value|score|p_value|se$|ci)", re.IGNORECASE)


def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def flat(obj, prefix="", out=None):
    if out is None:
        out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            flat(v, key, out)
    elif isinstance(obj, list):
        out[prefix] = json.dumps(obj, ensure_ascii=False, sort_keys=True)[:400]
    else:
        out[prefix] = obj
    return out


def is_restrictive(v) -> bool:
    if isinstance(v, bool):
        return v is False
    if isinstance(v, str):
        lv = v.strip().lower()
        if lv in RESTRICTIVE_VALUES:
            return True
        return any(s in lv for s in RESTRICTIVE_STR_SUBSTR)
    return False


def is_metric_key(k: str) -> bool:
    leaf = k.split(".")[-1]
    return bool(METRIC_KEY_RE.search(leaf))


# ---------- 结构挖掘 ----------

ARM_GROUP_KEYS = ("variants", "arms", "conditions", "mutants", "ab", "groups",
                  "per_arm", "per_condition", "arms_pooled", "arms_per_band",
                  "rows", "treatments")
# 臂身份键：排除 kind/family（那是网格维，不是臂身份）
ARM_ROW_ID_KEYS = ("variant", "mutant", "arm", "cond", "condition", "label", "name",
                   "tag", "arm_id", "group", "id", "intervention")
CONFIG_CONTAINER_RE = re.compile(
    r"(config|params|settings|fixed|cfg|setup|arm_config|per_arm_config|arms_config|"
    r"variant_config|mutant_config|defaults)$", re.IGNORECASE)


def mine_arm_structures(node, path="", found=None):
    """臂分组结构（度量/混合行均可，供 R2/R3/R4 用）。"""
    if found is None:
        found = []
    if isinstance(node, dict):
        for gk in ARM_GROUP_KEYS:
            v = node.get(gk)
            if isinstance(v, list) and v and isinstance(v[0], dict):
                arms = {}
                for i, row in enumerate(v):
                    ident = None
                    for ik in ARM_ROW_ID_KEYS:
                        if ik in row and isinstance(row[ik], (str, int, float)):
                            ident = str(row[ik])
                            break
                    if ident is None:
                        ident = f"row{i}"
                    if ident in arms:
                        ident = f"{ident}#{i}"
                    arms[ident] = row
                if len(arms) >= 2:
                    found.append({"path": f"{path}.{gk}" if path else gk, "arms": arms})
            elif isinstance(v, dict) and len(v) >= 2:
                vals = list(v.values())
                if all(isinstance(x, dict) for x in vals):
                    found.append({"path": f"{path}.{gk}" if path else gk, "arms": dict(v)})
        for k, v in node.items():
            if isinstance(v, (dict, list)) and len(found) < 80:
                mine_arm_structures(v, f"{path}.{k}" if path else str(k), found)
    elif isinstance(node, list) and len(found) < 80:
        for i, item in enumerate(node[:200]):
            if isinstance(item, (dict, list)):
                mine_arm_structures(item, f"{path}[{i}]", found)
    return found


def mine_config_containers(node, path="", found=None):
    """显式配置容器：键名匹配 config/params/fixed/... 的 dict，或其下的臂字典。"""
    if found is None:
        found = []
    if isinstance(node, dict):
        for k, v in node.items():
            if CONFIG_CONTAINER_RE.search(str(k).split(".")[-1] if "." in str(k) else str(k)) or \
               CONFIG_CONTAINER_RE.search(str(k)):
                if isinstance(v, dict) and v:
                    found.append({"path": f"{path}.{k}" if path else str(k),
                                  "shared": flat(v),
                                  "arms": None})
                    # 容器内部若再分臂
                    if all(isinstance(x, dict) for x in v.values()) and len(v) >= 2:
                        found[-1]["arms"] = {str(kk): flat(vv) for kk, vv in v.items()}
                        found[-1]["shared"] = {}
                elif isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
                    arms = {}
                    for i, row in enumerate(v):
                        ident = None
                        for ik in ARM_ROW_ID_KEYS:
                            if ik in row:
                                ident = str(row[ik]); break
                        if ident is None:
                            ident = f"row{i}"
                        if ident in arms:
                            ident = f"{ident}#{i}"
                        arms[ident] = flat(row)
                    if len(arms) >= 2:
                        found.append({"path": f"{path}.{k}" if path else str(k),
                                      "shared": {}, "arms": arms})
            if isinstance(v, (dict, list)) and len(found) < 40:
                mine_config_containers(v, f"{path}.{k}" if path else str(k), found)
    elif isinstance(node, list) and len(found) < 40:
        for i, item in enumerate(node[:100]):
            if isinstance(item, (dict, list)):
                mine_config_containers(item, f"{path}[{i}]", found)
    return found


def find_paired_metric_dicts(node, path="", found=None):
    """base/both、criterion/truth 型配对度量 dict。"""
    if found is None:
        found = []
    pair_keys = [{"base", "both"}, {"base", "treat"}, {"criterion", "truth"},
                 {"control", "treat"}, {"baseline", "treat"}]
    if isinstance(node, dict):
        keys = set(node.keys())
        for pk in pair_keys:
            if pk <= keys and all(isinstance(node[k], dict) for k in pk):
                found.append({"path": path, "pair": {k: node[k] for k in pk}})
        for k, v in node.items():
            if isinstance(v, (dict, list)) and len(found) < 300:
                find_paired_metric_dicts(v, f"{path}.{k}" if path else str(k), found)
    elif isinstance(node, list):
        for i, item in enumerate(node[:300]):
            if isinstance(item, dict):
                find_paired_metric_dicts(item, f"{path}[{i}]", found)
    return found


# ---------- 规则 ----------

RE_ROLE_MAP = [
    re.compile(r"(基线|对照|参照|锚点)[臂组]?\s*[：:=为]\s*([A-Za-z0-9_|]+)"),
    re.compile(r"([A-Za-z0-9_|]+)\s*[（(]?(基线|对照|参照|锚点)[臂组]?[）)]?"),
]


def build_role_map(doc_text):
    """从文档文本抽臂名->角色映射（基线/对照）。"""
    role_map = {}
    for rx in RE_ROLE_MAP:
        for m in rx.finditer(doc_text):
            name, role = m.group(2), m.group(1)
            if name and len(name) <= 24:
                role_map[name] = "baseline" if ("基线" in role or "参照" in role or "锚点" in role) \
                    else "control"
    return role_map


def rule_r1(containers, declared_text, role_map):
    """显式配置容器里的臂间配置差集。"""
    findings = []
    declared_ids = set(RE_SNAKE_ID.findall(declared_text)) | set(m.group(1) for m in RE_KV.finditer(declared_text))
    for c in containers:
        arms = c.get("arms")
        if not arms or len(arms) < 2:
            continue
        names = list(arms.keys())
        all_keys = set()
        for f in arms.values():
            all_keys |= set(f.keys())
        for key in sorted(all_keys):
            if is_metric_key(key):
                continue
            vals = {n: arms[n].get(key, "__ABSENT__") for n in names}
            present = [n for n in names if vals[n] != "__ABSENT__"]
            leaf = key.split(".")[-1]
            declared = leaf in declared_ids or key in declared_ids
            if len(present) == len(names):
                restr = [n for n in names if is_restrictive(vals[n])]
                nonrestr = [n for n in names if not is_restrictive(vals[n])]
                if restr and nonrestr:
                    restr_roles = {role_map.get(n) or ("baseline" if ROLE_BASELINE.search(n) else
                                                       ("control" if ROLE_CONTROL.search(n) else None))
                                   for n in restr}
                    direction_known = restr_roles & {"baseline", "control"}
                    findings.append({
                        "type": "value_asymmetry", "key": key,
                        "values": {n: str(vals[n])[:60] for n in names},
                        "restrictive_on": restr,
                        "restrictive_role": sorted(x for x in restr_roles if x) or ["unclear"],
                        "declared_in_doc": declared})
            else:
                absent = [n for n in names if vals[n] == "__ABSENT__"]
                absent_roles = {role_map.get(n) or ("baseline" if ROLE_BASELINE.search(n) else
                                                    ("control" if ROLE_CONTROL.search(n) else None))
                                for n in absent}
                findings.append({
                    "type": "key_only_in_one_arm", "key": key,
                    "present_on": present[:3], "absent_on": absent[:4],
                    "absent_role": sorted(x for x in absent_roles if x) or ["unclear"],
                    "value_on_holder": str(arms[present[0]].get(key))[:60] if present else None,
                    "declared_in_doc": declared})
    return findings


def degenerate_row(f) -> bool:
    """零信息简并行：早死生命（alive=False 且未进食未触发）或从不活动的臂聚合。"""
    al = f.get("alive")
    meals = f.get("meals")
    fired = f.get("fired")
    if al is False and not meals and not fired:
        return True
    if isinstance(meals, (int, float)) and meals == 0 \
            and isinstance(fired, (int, float)) and fired == 0 \
            and f.get("probe_hit") in (0, None):
        return True
    return False


def rule_r3(artifact_data, arm_structures):
    """惰性扰动：行 vs 顶层 baseline 共享度量键全等；或行间全度量恒等簇。

    恒等簇仅对显式臂身份行成立（fallback row{i} 不算）；行含 seed（生命级粒度）时
    要求两行 seed 相同，且至少一个相同键是真正结果键（非 band/seed）——同 seed 同臂
    的确定性重跑不报（strip 掉 "#i" 去重后缀后臂名须不同）。"""
    findings = []
    NON_OUTCOME = {"band", "seed", "g0", "date", "docs"}
    baseline = artifact_data.get("baseline") if isinstance(artifact_data, dict) else None
    base_flat = flat(baseline) if isinstance(baseline, dict) else None
    for st in arm_structures:
        arms = st["arms"]
        names = list(arms.keys())
        # fallback 身份（row{i}）的结构：只做 row_equals_baseline，不做簇比较
        fallback_identity = all(re.fullmatch(r"row\d+", n) for n in names)
        # a) vs 顶层 baseline（要求度量键全覆盖，防「共享键相等但行有额外度量」的假同）
        if base_flat:
            for n in names:
                if ROLE_DECLARED_INERT.search(n):
                    continue
                row_flat = flat(arms[n])
                shared = [k for k in base_flat if k in row_flat and is_metric_key(k)
                          and isinstance(base_flat[k], (int, float, str, bool))
                          and k.split(".")[-1] not in NON_OUTCOME]
                row_only = [k for k, v in row_flat.items()
                            if is_metric_key(k) and k not in base_flat
                            and k.split(".")[-1] not in NON_OUTCOME]
                ident = [k for k in shared if row_flat[k] == base_flat[k]]
                if len(shared) >= 3 and len(ident) == len(shared) and not row_only:
                    findings.append({"type": "row_equals_baseline", "arm": n, "path": st["path"],
                                     "identical_keys": ident[:8]})
        # b) 行间恒等簇（显式臂身份 + 不同臂名；生命级行须同 seed）
        if fallback_identity:
            continue
        flats = {n: flat(arms[n]) for n in names}
        stripped = [n.split("#")[0] for n in names]
        for i, a in enumerate(names):
            if ROLE_DECLARED_INERT.search(a):
                continue
            for j in range(i + 1, len(names)):
                b = names[j]
                if ROLE_DECLARED_INERT.search(b):
                    continue
                if stripped[i] == stripped[j]:
                    continue  # 同名臂（#i 去重）——确定性重跑或分桶，不报
                fa, fb = flats[a], flats[b]
                # 生命级行：seed 须相同（不同 seed 的结果差是世界驱动，非口径问题）
                if "seed" in fa and "seed" in fb and fa["seed"] != fb["seed"]:
                    continue
                if degenerate_row(fa) or degenerate_row(fb):
                    continue
                ka = [k for k, v in fa.items()
                      if is_metric_key(k) and isinstance(v, (int, float, str, bool))
                      and k in fb and k.split(".")[-1] not in NON_OUTCOME]
                eq = [k for k in ka if fa[k] == fb[k]]
                # 退化守卫：恒等行若全部数值结果为 0/None/False（早死生命、从不触发的臂）
                # 则是零信息简并，不是惰性扰动
                non_degenerate = any(isinstance(fa[k], (int, float)) and fa[k] != 0 for k in eq)
                if len(ka) >= 3 and len(eq) == len(ka) and non_degenerate:
                    findings.append({"type": "identity_cluster", "path": st["path"],
                                     "arms": [stripped[i], stripped[j]],
                                     "identical_keys": eq[:8]})
    return findings


def rule_r4(pairs, doc_text):
    """配对度量中受保护键恰好相等（判据≤/不增型被平凡满足）。按产物聚合。"""
    guard_lang = bool(re.search(r"不增|≤|<=|判据|guard|criterion", doc_text))
    agg = {"n_pairs": len(pairs), "n_pairs_with_equality": 0,
           "equal_keys_seen": [], "guard_language_in_doc": guard_lang}
    for pr in pairs:
        pk = list(pr["pair"].keys())
        fa, fb = flat(pr["pair"][pk[0]]), flat(pr["pair"][pk[1]])
        shared = set(fa) & set(fb)
        eq = []
        for k in shared:
            va, vb = fa[k], fb[k]
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)) and va == vb:
                eq.append(k)
            elif va == vb:
                eq.append(k)
        if eq:
            agg["n_pairs_with_equality"] += 1
            for k in eq:
                leaf = k.split(".")[-1]
                if leaf not in agg["equal_keys_seen"]:
                    agg["equal_keys_seen"].append(leaf)
    agg["equal_keys_seen"] = agg["equal_keys_seen"][:12]
    return agg


def rule_r5_walk(node, path=""):
    hits = []
    def walk(o, p):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, f"{p}.{k}" if p else str(k))
        elif isinstance(o, list):
            for i, v in enumerate(o[:100]):
                walk(v, f"{p}[{i}]")
        elif isinstance(o, str):
            low = o.lower()
            for m in R5_MARKERS:
                if m.lower() in low or m in o:
                    citation = bool(re.search(r"docs/\d{2,4}\s*[（(]", o))
                    hits.append({"path": p, "marker": m,
                                 "strong": m in R5_STRONG and not citation,
                                 "citation_context": citation,
                                 "excerpt": o[:200]})
                    break
    walk(node, path)
    return hits


def rule_r2_walk(node, path=""):
    """逃逸/惰性标记：caught==False、inert_mutant、顶层 escape verdict、重算逃逸 vs 自报矛盾。"""
    hits = []
    def row_id(d, p):
        for ik in ("id", "variant", "mutant", "arm", "name", "condition", "label"):
            if ik in d:
                return str(d[ik])
        return p
    if isinstance(node, dict):
        if node.get("caught") is False:
            hits.append({"kind": "caught_false", "arm": row_id(node, path),
                         "detail": {"lock": node.get("lock"), "verdict": node.get("verdict")}})
        esc = node.get("escaped", node.get("escaped_within_scope"))
        sre = node.get("self_reported_escaped")
        if esc is True and sre is False:
            hits.append({"kind": "recomputed_escape_not_self_reported", "arm": row_id(node, path),
                         "detail": {"escaped": esc, "self_reported_escaped": sre}})
        for k in ("inert_mutant", "inert_variants", "lazy_mutants"):
            if k in node and node[k]:
                hits.append({"kind": "inert_mutant_declared", "arm": str(node[k]),
                             "detail": {k: node[k]}})
        v = node.get("verdict")
        if isinstance(v, str) and "escape" in v.lower():
            hits.append({"kind": "verdict_escape", "arm": row_id(node, path), "detail": {"verdict": v}})
        for k, vv in node.items():
            if isinstance(vv, (dict, list)) and len(hits) < 60:
                hits.extend(rule_r2_walk(vv, f"{path}.{k}" if path else str(k)))
    elif isinstance(node, list):
        for i, item in enumerate(node[:200]):
            if isinstance(item, (dict, list)):
                hits.extend(rule_r2_walk(item, f"{path}[{i}]"))
    return hits


def rule_r8(text):
    """文档臂描述句限制词不对称。"""
    findings = []
    sentences = [s for s in ARM_SENT_SPLIT.split(text) if s and ARM_NAME_RE.search(s)]
    arm_profiles = {}
    for s in sentences:
        for m in set(ARM_NAME_RE.findall(s)):
            arm_profiles.setdefault(m, [])
            arm_profiles[m].append(s.strip()[:160])
    names = list(arm_profiles.keys())
    if len(names) >= 2:
        for a in names:
            for b in names:
                if a >= b:
                    continue
                ra = {w for s in arm_profiles[a] for w in ARM_RESTRICT_WORDS if w in s}
                rb = {w for s in arm_profiles[b] for w in ARM_RESTRICT_WORDS if w in s}
                only_a = ra - rb
                only_b = rb - ra
                if only_a and not only_b:
                    findings.append({"type": "restrictive_words_asymmetric",
                                     "arm_with_restrictions": a, "arm_without": b,
                                     "words_only_in_first": sorted(only_a)[:6],
                                     "example": arm_profiles[a][0]})
    return findings[:4]


# ---------- 主流程 ----------

def scan_doc(doc_path: Path):
    doc_id = int(doc_path.name.split("_")[0])
    text = read_text(doc_path)
    # 预注册文档合并（声明维度以「预注册+结果」两份文本为准）
    pre_text = ""
    m_pre = re.search(r"预注册[：:]\s*docs/(\d+)", text)
    if m_pre:
        pc = sorted(DOCS.glob(f"{m_pre.group(1)}_*.md"))
        if pc:
            pre_text = read_text(pc[0])
    declared_text = text + "\n" + pre_text
    rec = {"doc": doc_path.name, "doc_id": doc_id,
           "is_comparison_class": bool(RE_COMPARE_DOC.search(text)),
           "artifacts_loaded": [], "artifacts_missing": [], "findings": []}
    if not rec["is_comparison_class"]:
        return rec

    refs = sorted(set(RE_RESULT_REF.findall(text)))
    # 花括号展开：results/mutation_check_1375{,_v2,_v3,_v4}.json
    expanded = set()
    for m in re.finditer(r"results/([A-Za-z0-9_]+)\{([^}]*)\}\.json", text):
        stem, alts = m.group(1), m.group(2)
        for alt in alts.split(","):
            expanded.add(stem + alt + ".json")
    refs = sorted(set(refs) | expanded)
    mined = []
    pairs = []
    r5_hits = []
    r2_hits = []
    top_datas = []
    for ref in refs:
        ap = RESULTS / ref.split("/")[-1]
        if not ap.exists():
            rec["artifacts_missing"].append(ref); continue
        if ap.stat().st_size > ARTIFACT_SIZE_CAP:
            rec["artifacts_missing"].append(ref + " [too large]"); continue
        try:
            data = json.loads(ap.read_text(encoding="utf-8", errors="replace"))
        except (json.JSONDecodeError, OSError):
            rec["artifacts_missing"].append(ref + " [unparseable]"); continue
        rec["artifacts_loaded"].append(ref)
        top_datas.append((ref, data))
        for st in mine_arm_structures(data):
            mined.append((ref, st))
        for pr in find_paired_metric_dicts(data):
            pairs.append((ref, pr))
        for h in rule_r5_walk(data):
            r5_hits.append((ref, h))
        for h in rule_r2_walk(data):
            r2_hits.append((ref, h))

    def add(rule, detail, confidence, note, artifact=None, posthoc=False):
        rec["findings"].append({"rule": rule, "detail": detail, "confidence": confidence,
                                "note": note, **({"artifact": artifact} if artifact else {}),
                                **({"posthoc_only": True} if posthoc else {})})

    # R2
    declared_escape_round = ("逃逸" in text and re.search(r"确认|主张|预期|自认", text))
    seen_r2 = set()
    for ref, h in r2_hits:
        key = (ref, h["kind"], str(h.get("arm")))
        if key in seen_r2:
            continue
        seen_r2.add(key)
        if h["kind"] == "recomputed_escape_not_self_reported":
            conf = "high"
        elif h["kind"] == "inert_mutant_declared":
            conf = "medium"
        elif declared_escape_round:
            conf = "medium"
        else:
            conf = "high"
        add("R2_escape_or_inert_marker", h, conf,
            {"caught_false": "配对对照可观测差为零（变异逃过锁/对照侧未动）：扰动可能恒保守或未达观测面",
             "inert_mutant_declared": "产物自declared惰性变异：该臂对照可观测面可能不足，须人工核",
             "recomputed_escape_not_self_reported": "重算发现逃逸而轮次未自报：口径不一致嫌疑最高",
             "verdict_escape": "产物verdict含escape：配对对照零可观测差"}[h["kind"]], artifact=ref)

    # R3（按产物聚合，防洪水）
    for ref, data in top_datas:
        sts = [st for r, st in mined if r == ref]
        r3f = rule_r3(data, sts)
        if r3f:
            add("R3_lazy_perturbation_identity",
                {"n": len(r3f),
                 "row_equals_baseline": [f for f in r3f if f["type"] == "row_equals_baseline"][:6],
                 "identity_clusters": [f for f in r3f if f["type"] == "identity_cluster"][:6]},
                "medium",
                "该臂（行）与基线/另一臂在全部可比度量键上逐键相等：扰动惰性或未接入观测面"
                "（也可能是真零效应或声明惰性臂，须人工判装置）", artifact=ref)

    # R1（显式配置容器）
    role_map = build_role_map(declared_text)
    for ref, data in top_datas:
        containers = mine_config_containers(data)
        r1 = rule_r1(containers, declared_text, role_map)
        undec = [f for f in r1 if not f.get("declared_in_doc")]
        dec = [f for f in r1 if f.get("declared_in_doc")]
        if undec:
            key_only_ref = [f for f in undec if f["type"] == "key_only_in_one_arm"
                            and set(f.get("absent_role", ["unclear"])) & {"baseline", "control"}]
            val_asym_ref = [f for f in undec if f["type"] == "value_asymmetry"
                            and set(f.get("restrictive_role", ["unclear"])) & {"baseline", "control"}]
            conf = "high" if (key_only_ref or val_asym_ref) else "medium"
            add("R1_undeclared_arm_config_asymmetry",
                {"n": len(undec),
                 "reference_side_hit": bool(key_only_ref or val_asym_ref),
                 "examples": undec[:6]},
                conf,
                "显式配置容器中臂间配置差且键名未在预注册/结果文本出现：对照/参照臂可能承受"
                "基线不承受的自加约束（制度补丁④主检目标）。restrictive/absent_role 标 "
                "unclear 时方向无法机械判定（medium）；命中参照侧为 high。须人工核对照具语义",
                artifact=ref)
        if dec:
            add("R1_declared_dim_info", {"n": len(dec), "examples": dec[:4]}, "low",
                "臂间配置差但键名出现在预注册/结果文本：可能为预注册声明的操纵维度", artifact=ref)

    # R4（按产物聚合）
    by_ref = {}
    for ref, pr in pairs:
        by_ref.setdefault(ref, []).append(pr)
    for ref, prs in by_ref.items():
        agg = rule_r4(prs, declared_text)
        if agg["n_pairs_with_equality"] > 0:
            conf = "medium" if agg["guard_language_in_doc"] else "low"
            add("R4_trivial_guard_equality", agg, conf,
                "base/both（criterion/truth）配对中受保护度量逐对恰好相等：若判据为「不增/≤」"
                "型则被平凡满足，无区分力（equal 恒真）", artifact=ref)

    # R5
    seen_r5 = set()
    for ref, h in r5_hits:
        key = (ref, h["path"])
        if key in seen_r5:
            continue
        seen_r5.add(key)
        add("R5_structural_triviality_marker", h, "high" if h["strong"] else "medium",
            "产物自含结构性平凡/恒等承认：对照的分歧被构造排除，相关 FP/FN 计数非测量所得",
            artifact=ref)

    # R6（posthoc）
    r6 = [m for m in R6_MARKERS if m in text]
    if r6:
        add("R6_doc_text_self_correction", {"markers": sorted(set(r6))}, "low",
            "文档文本自认口径类错误：事后标记，非独立证据（posthoc_only）", posthoc=True)

    # R7
    m7 = RE_UNIVERSAL.search(text)
    if m7 and re.search(r"红队|逃逸|变异|mutation|red.?team", text, re.IGNORECASE):
        add("R7_universal_quantifier_criterion",
            {"excerpt": text[max(0, m7.start() - 60): m7.end() + 60]}, "medium",
            "判据含全称量词（每个…必须）且上下文为逃逸/变异主张：存在主张可能被误核为全称")

    # R8
    for f in rule_r8(text):
        add("R8_doc_text_arm_asymmetry", f, "low",
            "文档臂描述句限制词不对称：可能为声明的操纵维度，也可能为未声明的对照自加约束")

    rec["n_findings"] = len([f for f in rec["findings"] if not f.get("posthoc_only")])
    rec["n_findings_posthoc"] = len([f for f in rec["findings"] if f.get("posthoc_only")])
    return rec


def main():
    doc_files = {}
    for p in sorted(DOCS.glob("*.md")):
        m = re.match(r"^(\d+)_", p.name)
        if not m:
            continue
        did = int(m.group(1))
        if DOC_RANGE[0] <= did <= DOC_RANGE[1]:
            doc_files.setdefault(did, []).append(p)
    missing = [n for n in KNOWN_BAD if n not in doc_files]
    for n in missing:
        doc_files[n] = sorted(DOCS.glob(f"{n}_*.md"))
    ordered = [p for did in sorted(doc_files) for p in doc_files[did]]

    results = []
    for p in ordered:
        try:
            results.append(scan_doc(p))
        except Exception as e:
            results.append({"doc": p.name, "error": repr(e), "n_findings": 0})

    comp = [r for r in results if r.get("is_comparison_class")]
    flagged = [r for r in comp if r.get("n_findings", 0) > 0]

    conf_counts = {"high": 0, "medium": 0, "low": 0}
    for r in comp:
        for f in r["findings"]:
            if f.get("posthoc_only"):
                continue
            conf_counts[f.get("confidence", "low")] += 1

    known_eval = {}
    for did in sorted(set(KNOWN_BAD + KNOWN_BAD_RELATED)):
        rs = [r for r in results if r.get("doc_id") == did]
        if not rs:
            known_eval[str(did)] = {"present_in_scan": False}
            continue
        r = rs[0]
        rules = {}
        for f in r["findings"]:
            rules.setdefault(f["rule"], []).append(f.get("confidence"))
        atrt = {k: v for k, v in rules.items() if k != "R6_doc_text_self_correction"}
        known_eval[str(did)] = {"present_in_scan": True, "rules_fired": rules,
                                "at_round_time_rules": atrt,
                                "caught_at_round_time": bool(atrt),
                                "caught_posthoc": bool(rules)}

    payload = {
        "what": "A3 对照口径不对齐批量检查器（一次性）",
        "date": "2026-11-17",
        "scope": {"doc_range": list(DOC_RANGE), "n_docs_scanned": len(results),
                  "n_comparison_class": len(comp), "n_flagged": len(flagged),
                  "known_bad": KNOWN_BAD, "known_bad_related": KNOWN_BAD_RELATED},
        "confidence_counts_non_posthoc": conf_counts,
        "known_bad_sensitivity": known_eval,
        "flagged_docs": [
            {"doc": r["doc"], "n_findings": r.get("n_findings", 0),
             "rules": sorted(set(f["rule"] for f in r["findings"] if not f.get("posthoc_only"))),
             "max_confidence": (lambda cs: max(cs, key=lambda x: {"high": 0, "medium": 1, "low": 2}.get(x, 3))
                                if cs else "none")(
                 [f.get("confidence") for f in r["findings"] if not f.get("posthoc_only")]),
             "findings": r["findings"]} for r in flagged],
        "unflagged_comparison_docs": [r["doc"] for r in comp if r.get("n_findings", 0) == 0],
        "doc_errors": [{"doc": r["doc"], "error": r["error"]} for r in results if r.get("error")],
        "limits": [
            "R1 只扫产物内显式配置容器；本仓库绝大多数对照产物只存臂级度量、不存逐臂配置"
            "（配置在运行脚本里），R1 覆盖面结构性受限——与 docs/869 预言的 delta_definition "
            "字段缺口同源。建议未来对照产物带 per-arm config 块与 delta_definition 字段",
            "R5 文本标记可能在轮内自纠时写入：at-round-time 只保证「轮收工时点产物已含标记」，"
            "不保证「执行前」",
            "R6 为事后文本标记，不计入可疑置信级，只用于敏感性核算",
            "R3/R4 的零差/恒等可能是真零效应或声明惰性臂；输出是「可疑」不是「定罪」",
        ],
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"scanned={len(results)} comparison_class={len(comp)} flagged={len(flagged)}")
    print("confidence(non-posthoc):", conf_counts)
    print("--- known-bad sensitivity ---")
    for k, v in known_eval.items():
        print(f"docs/{k}: at_round_time={v.get('caught_at_round_time')} "
              f"posthoc={v.get('caught_posthoc')} rules={list(v.get('at_round_time_rules', {}).keys())}")
    print("--- flagged (non-posthoc>0) ---")
    for r in flagged:
        print(f"{r['doc']}: n={r.get('n_findings', 0)} "
              f"rules={sorted(set(f['rule'] for f in r['findings'] if not f.get('posthoc_only')))}")
    print(f"OUT={OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

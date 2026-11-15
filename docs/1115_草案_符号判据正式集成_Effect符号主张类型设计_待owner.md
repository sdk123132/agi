# 1115 草案：符号判据正式集成 —— Effect 符号主张类型设计（待 owner，blocking⑭）

- 真实日期：2026-11-13（本机时钟 20:4x 落盘）
- 线：**chain**（因果认证 / RSI 合流；owner 北极星：架构能用+没人做过优先）
- 类型：**集成草案**（只写草案不执行；src/viability_agi/chain/types.py 等改动须 owner 指定单一 owner，blocking⑭ 未决）
- 上游：docs/1099/1101（符号判据两带确立，forage errors 降 >97%）+ docs/1103/1105（整合两带确立）+ docs/1113（推断层定位）→ 本文（把 scripts 层离线符号评估形式化为 src 层集成设计）
- 定位：符号判据当前是 **scripts 层离线评估函数**（eval_forage），链仍学区间。本文设计如何把符号主张**正式集成进 src 层 Effect/链归纳**，供 owner 拍板后由指定单一 owner 实施。**不修改任何 src 文件**。

gaps_considered: none

本文是集成草案（非实验预注册），不引用 forward claims registry 的 claim ID（用 none）。十项空隙自查：①现状——Effect 纯区间（types.py:57–114 核实），符号评估在 scripts eval_forage；②集成动机——符号判据两带确立但仅离线评估，正式集成使链原生表达符号主张；③设计——Effect 增 mode 字段（interval/sign）或 SignEffect 子类；④兼容性——默认 interval 逐位不变（硬规则1）；⑤序列化——to_dict/from_dict 增 mode 向后兼容；⑥归纳——observe_fit 对 forage 可选符号归纳；⑦契约测试——静态逐位/符号判定/序列化往返；⑧不动 src/；⑨无新带；⑩编号 1115 接续 docs_cursor=1114 已核唯一。

---

## 0. 一句话结论

符号判据（forage 判「增益>0 吃到/没吃到」而非精确区间）已两带确立（1099/1101，errors 降 >97%），但当前仅是 **scripts 层离线评估**（eval_forage），链归纳仍产出区间 Effect。本文设计把符号主张**正式集成进 src 层**：Effect 增 `mode` 字段（interval/sign，默认 interval），sign 模式 holds 按符号判定；归纳侧可选 forage 符号归纳。**默认 interval 逐位不变**（硬规则1），序列化向后兼容。src 改动留 owner（blocking⑭），本文不执行。

---

## 1. 现状（源码核实）

**Effect**（src/viability_agi/chain/types.py:57–114）：
- frozen dataclass，字段 energy_lo/hi、integrity_lo/hi（纯区间，无分布，注释「No distribution」）。
- `holds(d_energy, d_integrity)`（:70）：区间包含判定。
- `exact/widen_to/contains/width/show/to_dict`：均区间语义。
- **无符号语义**——无法原生表达「吃到/没吃到」。

**符号判据现状**（scripts/stage9_forage_sign_predicate.py eval_forage）：
- 离线评估函数：forage 主张若 energy_lo>0 视为「吃到」（正确 iff d_energy>0），energy_hi<=0 视为「没吃到」（正确 iff d_energy<=0），跨 0 回退区间。
- **不改链归纳**——链仍学区间 Effect，符号只是评估时重判。

**缺口**：符号判据是评估层补丁，非链原生能力。正式集成使链能**归纳并表达**符号主张（而非仅评估时重判）。

---

## 2. 集成设计（两选项，供 owner 拍板）

### 选项 A：Effect 增 mode 字段（推荐，最小改动）

```python
@dataclass(frozen=True)
class Effect:
    energy_lo: float
    energy_hi: float
    integrity_lo: float = 0.0
    integrity_hi: float = 0.0
    mode: str = "interval"   # 新增："interval"（默认）| "sign"

    def holds(self, d_energy, d_integrity) -> bool:
        if self.mode == "sign":
            # 符号判定：energy_lo>0 → 吃到主张；energy_hi<=0 → 没吃到主张
            if self.energy_lo > FLOAT_TOL:
                return d_energy > FLOAT_TOL
            if self.energy_hi <= FLOAT_TOL:
                return d_energy <= FLOAT_TOL
            # 跨 0 回退区间
        return (区间判定，原逻辑)
```

- **默认 mode="interval"**：现有所有 Effect 构造逐位不变（硬规则1）。
- sign 模式：energy_lo/hi 编码符号主张（>0 吃到 / <=0 没吃到），holds 按符号。
- to_dict/from_dict 增 mode 键，缺省 "interval"（旧序列化向后兼容）。
- show：sign 模式显示「吃到」/「没吃到」而非区间。

**优点**：改动集中（Effect 一处），默认不变，向后兼容。
**缺点**：mode 字段使 Effect 语义二分，须确保 widen_to/contains 在 sign 模式语义一致（或 sign 模式禁用 widen）。

### 选项 B：SignEffect 子类（更清晰但改动大）

```python
class SignEffect(Effect):
    sign: str  # "eat" | "no_eat"
    def holds(...): 按 sign 判定
```

- 独立类型，语义清晰；但须改链归纳/序列化/匹配多处识别 SignEffect。
- **改动面大**，不推荐起步。

**推荐选项 A**（最小改动，默认不变）。

---

## 3. 归纳侧集成（可选，分阶段）

**阶段 1（仅评估集成）**：Effect 支持 sign 模式 + holds 符号判定，但链归纳仍产 interval；评估时可按需把 forage interval 主张转 sign 判定（等价当前 eval_forage，但纳入 src）。**最小可用**。

**阶段 2（归纳集成）**：observe_fit 对 forage 动作可选符号归纳——把 forage 结果归纳为 sign 主张（d_energy>0 → eat，<=0 → no_eat），而非精确区间。须新 flag（默认关闭，硬规则1）。**这使链原生表达符号因果**，但改归纳逻辑须更充分验证。

**建议**：先阶段 1（评估集成，低风险），阶段 2（归纳集成）另预注册验证。

---

## 4. 契约测试建议（实施时必附）

1. **默认逐位不变**：mode="interval" 时 Effect.holds/widen_to/contains/to_dict 与现版逐位一致；现有链测试（pytest 737 项）全过。
2. **符号判定正确**：sign eat 主张 d_energy>0 真 / <=0 假；sign no_eat 主张 d_energy<=0 真 / >0 假；跨 0 回退区间。
3. **序列化往返**：sign Effect to_dict→from_dict 逐位还原；旧 interval 序列化（无 mode 键）读回 mode="interval"。
4. **符号判据复现**：集成后 forage 符号评估须复现 1099/1101 读数（errors 降 >97%）。
5. **零漂移**：同种子重跑逐位一致。

---

## 5. 边界与纪律

1. **本文只写草案，不执行 src 改动**：types.py/learn.py/chain.py 属 src/，改动须 owner 指定单一 owner（blocking⑭ 未决）。
2. **默认不变**（硬规则1）：mode 默认 interval，新机制默认关闭。
3. **不跑实验、不占新带**：纯草案。
4. **符号判据已两带确立**（1099/1101）：集成是工程形式化，不改变已确立结论；集成后须复现读数。
5. **与推断层定位衔接**（1113/1114）：符号判据集成属推断层工程完善（链原生表达符号因果），不涉及决策层增量（决策层是开放难题）。
6. **实施优先级**：owner 拍板后，阶段 1（评估集成）改动小可一轮实施+复验；阶段 2（归纳集成）另预注册。

---

## 6. 纪律自查

- [x] 只写草案不执行 src 改动（blocking⑭ 留 owner）
- [x] 源码核实（Effect types.py:57–114 纯区间，符号评估在 scripts eval_forage）
- [x] 两设计选项（A mode 字段推荐/B 子类）+ 分阶段归纳集成 + 契约测试
- [x] 默认 interval 逐位不变（硬规则1）；序列化向后兼容
- [x] 不跑实验、不占新带、不动 src/、不改 registered_*
- [x] 日期真实；编号 1115 接续 docs_cursor=1114 已核唯一；gaps_considered 行首 none 合规
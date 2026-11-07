"""AL8：L1「更新→独立验证→回滚」闭环最小可运行原型。

[ALGO-LAB 探索] 本包属于 algo_lab 隔离区，不进入正式证据链，行为未冻结。
包装层设计：不改主仓库任何文件；CuriosityAgent 的记忆状态通过
snapshot.capture/restore 整体出入"候选版本"，验证器用 k 条独立验证命
做配对差分，门槛预注册，晋升或回滚全部写哈希链审计日志。

模块：
- snapshot.py  记忆状态快照（完整可回滚快照 + SHA-256 摘要）
- versions.py  候选版本账本（propose/promote/reject）
- verifier.py  独立验证器（k 验证命、配对差分、预注册门槛）
- injectors.py 三类错误更新注入（投毒/统计污染/规则破坏）
- loop.py      可验证的一条命（直连 vs 闭环两种处理）
- audit.py     审计日志（复用主仓库 event_log.JsonlEventLog 哈希链）

对应判据：docs/105 §4 L1「注入一次错误的记忆更新，个体能检测、拒绝
并回退，且存活不降」。
"""

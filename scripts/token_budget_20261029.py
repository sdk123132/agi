budget = 300_000_000
packages = {
    "生物自维持与可学习增量": 70_000_000,
    "神经符号记忆与世界模型": 70_000_000,
    "持续自学习、恢复与回滚": 50_000_000,
    "统计功效、实验设计与审计": 40_000_000,
    "独立红队与反证复现": 40_000_000,
    "综合、淘汰与下一轮路线": 30_000_000,
}
assert all(isinstance(value, int) and value > 0 for value in packages.values())
assert sum(packages.values()) == budget
for name, value in packages.items():
    print(f"{name}\t{value}\t{value / budget:.2%}")
print(f"合计\t{sum(packages.values())}\t{sum(packages.values()) / budget:.2%}")

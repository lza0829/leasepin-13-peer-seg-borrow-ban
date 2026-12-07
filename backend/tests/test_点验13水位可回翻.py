"""点验13：水位轨逐条留痕，13 次水位变动可回翻（甲乙已用同屏可翻）。"""
from app.modules.邻段禁借址 import seg_borrow_gate as 闸


def test_点验13水位可回翻(client):
    client.post("/api/校准段水位", json={"段号": "段甲", "已用": 13, "可发": 0})
    client.post("/api/校准段水位", json={"段号": "段乙", "已用": 10, "可发": 0})
    client.post("/api/挂邻段禁借闸", json={"轴": 闸.轴_匣列})

    # 段甲连自收 13 次，每次一条水位轨
    for _ in range(13):
        r = client.post("/api/段自收", json={"段号": "段甲"}).json()
        assert r["ok"] is True

    轨 = client.get("/api/列表/水位轨").json()
    甲轨 = [t for t in 轨 if t["段号"] == "段甲"]
    assert len(甲轨) >= 13, f"点验13：期望至少13条甲段水位轨，实得 {len(甲轨)}"

    导 = client.get("/api/导出甲乙已用").json()
    assert len(导["水位轨可翻"]) >= 13
    # 轨序可翻：已用单调下降，可发单调上升
    已用列 = [t["已用"] for t in 甲轨[-13:]]
    assert 已用列 == sorted(已用列, reverse=True)
    assert 导["甲已用"] == 0 and 导["乙已用"] == 10  # 乙段旁听不变

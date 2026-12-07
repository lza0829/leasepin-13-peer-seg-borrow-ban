"""验收：乙段自收绿。本段自收是正例，不涉邻段、不需禁借证，必须绿。"""
import pytest

from app.modules.邻段禁借址 import seg_borrow_gate as 闸


@pytest.mark.parametrize("轴", [闸.轴_匣列, 闸.轴_证链])
def test_乙段自收正例绿(client, 轴):
    client.post("/api/校准段水位", json={"段号": "段甲", "已用": 8, "可发": 5})
    client.post("/api/校准段水位", json={"段号": "段乙", "已用": 6, "可发": 4})
    client.post("/api/挂邻段禁借闸", json={"轴": 轴})

    # 不发任何禁借证：本段自收仍须绿
    r = client.post("/api/段自收", json={"段号": "段乙"}).json()
    assert r["ok"] is True
    assert r["段号"] == "段乙"
    assert r["前已用"] == 6 and r["已用"] == 5 and r["可发"] == 5

    # 甲段旁听，水位不许串味
    屏 = client.get("/api/导出甲乙已用").json()["甲乙已用同屏"]
    assert 屏["段甲"]["已用"] == 8 and 屏["段甲"]["可发"] == 5
    assert 屏["段乙"]["已用"] == 5 and 屏["段乙"]["可发"] == 5


def test_甲段自收复测(client):
    client.post("/api/校准段水位", json={"段号": "段甲", "已用": 4, "可发": 9})
    client.post("/api/校准段水位", json={"段号": "段乙", "已用": 3, "可发": 7})
    client.post("/api/挂邻段禁借闸", json={"轴": 闸.轴_匣列})
    r = client.post("/api/段自收", json={"段号": "段甲"}).json()
    assert r["ok"] is True and r["已用"] == 3 and r["可发"] == 10
    屏 = client.get("/api/导出甲乙已用").json()["甲乙已用同屏"]
    assert 屏["段乙"]["已用"] == 3 and 屏["段乙"]["可发"] == 7

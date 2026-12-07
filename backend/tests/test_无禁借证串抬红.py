"""验收：无禁借证串抬红。无证却乙段已用下降/甲段回收即错，败方码=邻段串抬。"""
import pytest

from app.modules.邻段禁借址 import seg_borrow_gate as 闸


@pytest.mark.parametrize("轴", [闸.轴_匣列, 闸.轴_证链])
def test_无证回收红_乙段水位不动(client, 轴):
    client.post("/api/校准段水位", json={"段号": "段甲", "已用": 8, "可发": 5})
    client.post("/api/校准段水位", json={"段号": "段乙", "已用": 3, "可发": 7})
    client.post("/api/挂邻段禁借闸", json={"轴": 轴})
    # 禁借证栏保持空
    屏0 = client.get("/api/导出甲乙已用").json()
    assert 屏0["禁借证有无"] is False

    r = client.post("/api/邻段回收", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert r["ok"] is False
    # 无证却回收即错；匣列轴败方码钉死邻段串抬，证链轴为禁借无证，均不得落写
    assert r["错码"] in ("邻段串抬", "禁借无证")

    屏1 = client.get("/api/导出甲乙已用").json()["甲乙已用同屏"]
    # 两段水位都不许变——无证不得发生任何串抬
    assert 屏1["段甲"]["已用"] == 8 and 屏1["段甲"]["可发"] == 5
    assert 屏1["段乙"]["已用"] == 3 and 屏1["段乙"]["可发"] == 7


def test_证链轴链断则红(client):
    client.post("/api/校准段水位", json={"段号": "段甲", "已用": 8, "可发": 5})
    client.post("/api/校准段水位", json={"段号": "段乙", "已用": 3, "可发": 7})
    client.post("/api/挂邻段禁借闸", json={"轴": 闸.轴_证链})
    z1 = client.post("/api/发禁借证", json={"甲段": "段甲", "乙段": "段乙"}).json()
    z2 = client.post("/api/发禁借证", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert z2["前证号"] == z1["证号"]  # 证号链相衔
    # 删链首：z2 的前证号悬空 → 链不全
    from app.db import connect

    con = connect()
    con.execute("DELETE FROM 禁借证 WHERE 证号=?", (z1["证号"],))
    con.commit()
    con.close()
    r = client.post("/api/邻段回收", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert r["ok"] is False and r["错码"] == "禁借链断"
    屏 = client.get("/api/导出甲乙已用").json()["甲乙已用同屏"]
    assert 屏["段乙"]["可发"] == 7  # 断链不落写


def test_未挂闸一切闸动作红(client):
    r = client.post("/api/邻段回收", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert r["ok"] is False and r["错码"] == "禁借无闸"

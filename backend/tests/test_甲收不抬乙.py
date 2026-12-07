"""验收：甲收不抬乙。甲段回收只能落本段，乙段可发水位一丝不抬。

路径：甲收不抬乙 → 乙段自收绿 → 半写回空 → 无证再串抬红（分见其余三袋测试）。
权威轴二选一，两轴各签一遍。
"""
import pytest

from app.modules.邻段禁借址 import seg_borrow_gate as 闸


@pytest.mark.parametrize("轴", [闸.轴_匣列, 闸.轴_证链])
def test_甲段回收不抬乙段可发(client, 轴):
    # 题面水位：甲段已用 8、可发 5；乙段可发偷偷涨 3 后钉为已用 3、可发 7
    assert client.post("/api/校准段水位", json={"段号": "段甲", "已用": 8, "可发": 5}).json()["ok"]
    assert client.post("/api/校准段水位", json={"段号": "段乙", "已用": 3, "可发": 7}).json()["ok"]

    挂 = client.post("/api/挂邻段禁借闸", json={"轴": 轴}).json()
    assert 挂["ok"] is True
    assert 挂["权威轴"] == 轴  # 权威轴只能选一

    # 禁借证栏先空：无证回收即红
    裸 = client.post("/api/邻段回收", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert 裸["ok"] is False
    assert 裸["错码"] in ("邻段串抬", "禁借无证")

    # 发禁借证：含甲段、乙段、证号
    证 = client.post("/api/发禁借证", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert 证["ok"] is True
    行 = 证["行"][0]
    assert 行["甲段"] == "段甲" and 行["乙段"] == "段乙" and 行["证号"]

    前 = client.get("/api/导出甲乙已用").json()
    收 = client.post("/api/邻段回收", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert 收["ok"] is True
    assert 收["证号"] == 证["证号"]  # 回收与禁借证同成败
    assert 收["甲已用"] == 7         # 甲段已用从 8 掉到 7（掉 1）
    # 乙段水位串味红线：已用、可发都不许动
    assert 收["乙已用"] == 3
    assert 收["乙可发"] == 前["甲乙已用同屏"]["段乙"]["可发"] == 7

    # 址核位列：甲段已用、乙段已用、禁借证有无
    核 = client.get("/api/址核位").json()
    assert 核["甲段已用"] == 7 and 核["乙段已用"] == 3 and 核["禁借证有无"] is True


@pytest.mark.parametrize("轴", [闸.轴_匣列, 闸.轴_证链])
def test_闯闸串抬被钉死(client, 轴):
    client.post("/api/校准段水位", json={"段号": "段甲", "已用": 8, "可发": 5})
    client.post("/api/校准段水位", json={"段号": "段乙", "已用": 3, "可发": 7})
    client.post("/api/挂邻段禁借闸", json={"轴": 轴})
    client.post("/api/发禁借证", json={"甲段": "段甲", "乙段": "段乙"})
    前 = client.get("/api/导出甲乙已用").json()["甲乙已用同屏"]["段乙"]

    闯 = client.post("/api/闯邻段闸", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert 闯["ok"] is False
    assert 闯["错码"] == "邻段串抬"  # 邻段串抬败方错码钉死

    后 = client.get("/api/导出甲乙已用").json()["甲乙已用同屏"]["段乙"]
    assert 后["可发"] == 前["可发"] and 后["已用"] == 前["已用"]

"""验收：禁借证残清。半截残证拉起即禁，残清回空后恢复可收。"""
from app.modules.邻段禁借址 import seg_borrow_gate as 闸


def test_残证拉起禁_残清回空_再收绿(client):
    client.post("/api/校准段水位", json={"段号": "段甲", "已用": 8, "可发": 5})
    client.post("/api/校准段水位", json={"段号": "段乙", "已用": 3, "可发": 7})
    client.post("/api/挂邻段禁借闸", json={"轴": 闸.轴_匣列})

    # 撕半：残证落库，甲段已用先降到 7，乙段可发未抬
    撕 = client.post(
        "/api/撕半禁借证", json={"甲段": "段甲", "乙段": "段乙", "残钥": "残钥-1"}
    ).json()
    assert 撕["ok"] is True
    assert 撕["基线"] == {"甲已用": 8, "甲可发": 5}
    半 = client.get("/api/导出甲乙已用").json()["甲乙已用同屏"]
    assert 半["段甲"]["已用"] == 7
    assert 半["段乙"]["可发"] == 7  # 半截未抬乙

    # 残证半截拉起后禁止假串抬
    拉 = client.post("/api/拉起残证", json={"残钥": "残钥-1"}).json()
    assert 拉["ok"] is False and 拉["错码"] == "禁借残证"
    # 残证未清前，正常回收也必须闭
    撞 = client.post("/api/邻段回收", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert 撞["ok"] is False and 撞["错码"] == "禁借残证"
    # 水位依旧是半写态，未被任何假串抬改动
    中 = client.get("/api/导出甲乙已用").json()["甲乙已用同屏"]
    assert 中["段甲"]["已用"] == 7 and 中["段乙"]["可发"] == 7

    # 残清：半写回空，甲段回到残前基线
    清 = client.post("/api/禁借证残清").json()
    assert 清["ok"] is True and 清["证号"] == 撕["证号"]
    回 = {w["段号"]: w for w in 清["段水位"]}
    assert 回["段甲"]["已用"] == 8 and 回["段甲"]["可发"] == 5
    assert 回["段乙"]["可发"] == 7

    # 残清后补全证再收，恢复绿
    client.post("/api/发禁借证", json={"甲段": "段甲", "乙段": "段乙"})
    收 = client.post("/api/邻段回收", json={"甲段": "段甲", "乙段": "段乙"}).json()
    assert 收["ok"] is True and 收["甲已用"] == 7
    assert 收["乙可发"] == 7


def test_无残证则残清红(client):
    client.post("/api/挂邻段禁借闸", json={"轴": 闸.轴_匣列})
    r = client.post("/api/禁借证残清").json()
    assert r["ok"] is False and r["错码"] == "禁借残证"

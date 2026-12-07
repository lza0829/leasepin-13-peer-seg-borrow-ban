"""邻段禁借闸 seg_borrow_gate。

权威轴二选一（元/禁借闸）：
- 匣已用列：以网段匣已用列（段水位.已用）为权威，邻段回收只许落本段，
  提交后断言邻段可发未被抬高，串抬即回滚，败方错码钉死「邻段串抬」。
- 禁借证号链：以禁借证号链（前证号 -> 证号）为权威，链不全即拒。

硬不变量：
- 甲段回收不得抬乙段可发水位；禁借证须同时含甲段、乙段、证号。
- 回收与禁借证同成败；半截残证（态='残'）只许残清，不许假串抬。
- 无禁借证而乙段已用下降即错，统一错码「邻段串抬」。
"""
from __future__ import annotations

import sqlite3
import threading

from app.db import connect, rows

# 闸结构（DDL/元键）初始化互斥：真并发下只许一个连接建表，其余直接复用
_闸启锁 = threading.Lock()

# 错码（前缀禁借；邻段串抬为败方钉死码）
错_无闸 = "禁借无闸"
错_残证 = "禁借残证"
错_无段 = "禁借无段"
错_同段 = "禁借同段"
错_无证 = "禁借无证"
错_链断 = "禁借链断"
错_串抬 = "邻段串抬"
错_锁撞 = "邻段串抬"

轴_匣列 = "匣已用列"
轴_证链 = "禁借证号链"
两轴 = (轴_匣列, 轴_证链)

DDL = """
CREATE TABLE IF NOT EXISTS 段水位(
  段号 TEXT PRIMARY KEY, 已用 INTEGER NOT NULL, 可发 INTEGER NOT NULL, 容量 INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS 禁借证(
  证号 TEXT PRIMARY KEY, 甲段 TEXT NOT NULL, 乙段 TEXT NOT NULL,
  前证号 TEXT, 态 TEXT NOT NULL, 残钥 TEXT, 基线 JSON
);
CREATE TABLE IF NOT EXISTS 水位轨(
  轨号 TEXT PRIMARY KEY, 段号 TEXT, 已用 INTEGER, 可发 INTEGER, 由文 TEXT
);
CREATE TABLE IF NOT EXISTS 闸锁(
  锁键 TEXT PRIMARY KEY, 占证号 TEXT
);
"""


def 初始化闸(con) -> None:
    # 双检：表已存在则无需拿锁，避免与并发写事务争库锁
    if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='段水位'").fetchone():
        return
    with _闸启锁:
        if not con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='段水位'"
        ).fetchone():
            con.executescript(DDL)
            for 键, 缺值 in (("禁借闸", ""), ("闸序号", "0")):
                if not con.execute("SELECT 1 FROM 元 WHERE 键=?", (键,)).fetchone():
                    con.execute("INSERT INTO 元(键,值) VALUES(?,?)", (键, 缺值))


def _闸轴(con):
    return con.execute("SELECT 值 FROM 元 WHERE 键='禁借闸'").fetchone()["值"]


def _下号(con, 前缀: str) -> str:
    n = int(con.execute("SELECT 值 FROM 元 WHERE 键='闸序号'").fetchone()["值"]) + 1
    con.execute("UPDATE 元 SET 值=? WHERE 键='闸序号'", (str(n),))
    return f"{前缀}-{n:04d}"


def _记轨(con, 段号: str, 由文: str) -> None:
    w = con.execute("SELECT * FROM 段水位 WHERE 段号=?", (段号,)).fetchone()
    if not w:
        return
    轨号 = _下号(con, "轨")
    con.execute(
        "INSERT INTO 水位轨(轨号,段号,已用,可发,由文) VALUES(?,?,?,?,?)",
        (轨号, 段号, w["已用"], w["可发"], 由文),
    )


def _确保段水位(con, 段号: str) -> None:
    if con.execute("SELECT 1 FROM 段水位 WHERE 段号=?", (段号,)).fetchone():
        return
    seg = con.execute("SELECT * FROM 网段匣 WHERE 段号=?", (段号,)).fetchone()
    if not seg:
        return
    起, 止 = int(str(seg["起始址"]).split(".")[-1]), int(str(seg["结束址"]).split(".")[-1])
    容量 = max(止 - 起 + 1, 0)
    con.execute(
        "INSERT INTO 段水位(段号,已用,可发,容量) VALUES(?,?,?,?)",
        (段号, 0, 容量, 容量),
    )
    _记轨(con, 段号, "开闸建水")


def 校准段水位(段号: str, 已用: int, 可发: int) -> dict:
    """测试/夹具入口：直接钉某段水位，并留可回翻的水位轨。"""
    con = connect()
    初始化闸(con)
    if not con.execute("SELECT 1 FROM 网段匣 WHERE 段号=?", (段号,)).fetchone():
        con.close()
        return {"ok": False, "错码": 错_无段}
    容量 = 已用 + 可发
    con.execute(
        "INSERT INTO 段水位(段号,已用,可发,容量) VALUES(?,?,?,?) "
        "ON CONFLICT(段号) DO UPDATE SET 已用=excluded.已用, 可发=excluded.可发, 容量=excluded.容量",
        (段号, 已用, 可发, 容量),
    )
    _记轨(con, 段号, "校准钉水")
    con.commit()
    行 = rows(con, "SELECT * FROM 段水位 WHERE 段号=?", (段号,))
    con.close()
    return {"ok": True, "行": 行}


def 挂邻段禁借闸(轴: str = 轴_匣列) -> dict:
    """权威轴只能选一：匣已用列 或 禁借证号链。"""
    if 轴 not in 两轴:
        return {"ok": False, "错码": "禁借轴非法"}
    con = connect()
    初始化闸(con)
    for 段号 in ("段甲", "段乙"):
        _确保段水位(con, 段号)
        _记轨(con, 段号, f"挂闸/{轴}")
    con.execute("UPDATE 元 SET 值=? WHERE 键='禁借闸'", (轴,))
    con.commit()
    轴v = _闸轴(con)
    水 = rows(con, "SELECT * FROM 段水位 ORDER BY 段号")
    con.close()
    return {"ok": True, "权威轴": 轴v, "段水位": 水}


def 摘邻段禁借闸() -> dict:
    con = connect()
    初始化闸(con)
    con.execute("UPDATE 元 SET 值='' WHERE 键='禁借闸'")
    con.commit()
    con.close()
    return {"ok": True, "权威轴": ""}


def 发禁借证(甲段: str, 乙段: str) -> dict:
    """禁借证含甲段、乙段、证号；证号链以前证号相衔。"""
    con = connect()
    初始化闸(con)
    if not _闸轴(con):
        con.close()
        return {"ok": False, "错码": 错_无闸}
    for s in (甲段, 乙段):
        if not con.execute("SELECT 1 FROM 网段匣 WHERE 段号=?", (s,)).fetchone():
            con.close()
            return {"ok": False, "错码": 错_无段}
    if 甲段 == 乙段:
        con.close()
        return {"ok": False, "错码": 错_同段}
    前 = con.execute(
        "SELECT 证号 FROM 禁借证 WHERE 甲段=? AND 乙段=? AND 态='全' ORDER BY rowid DESC LIMIT 1",
        (甲段, 乙段),
    ).fetchone()
    证号 = _下号(con, "禁借")
    con.execute(
        "INSERT INTO 禁借证(证号,甲段,乙段,前证号,态) VALUES(?,?,?,?,'全')",
        (证号, 甲段, 乙段, 前["证号"] if 前 else None),
    )
    con.commit()
    行 = rows(con, "SELECT * FROM 禁借证 WHERE 证号=?", (证号,))
    con.close()
    return {"ok": True, "证号": 证号, "前证号": 前["证号"] if 前 else None, "行": 行}


def 撕半禁借证(甲段: str, 乙段: str, 残钥: str) -> dict:
    """造半截残证：证落库、甲段已用先降，乙段可发未抬——同事务内的半写快照。"""
    con = connect()
    初始化闸(con)
    if not _闸轴(con):
        con.close()
        return {"ok": False, "错码": 错_无闸}
    for s in (甲段, 乙段):
        if not con.execute("SELECT 1 FROM 段水位 WHERE 段号=?", (s,)).fetchone():
            con.close()
            return {"ok": False, "错码": 错_无段}
    if con.execute("SELECT 1 FROM 禁借证 WHERE 态='残'").fetchone():
        con.close()
        return {"ok": False, "错码": 错_残证}
    wa = con.execute("SELECT * FROM 段水位 WHERE 段号=?", (甲段,)).fetchone()
    基线 = {"甲已用": wa["已用"], "甲可发": wa["可发"]}
    证号 = _下号(con, "禁借")
    import json as _json

    con.execute(
        "INSERT INTO 禁借证(证号,甲段,乙段,前证号,态,残钥,基线) VALUES(?,?,?,NULL,'残',?,?)",
        (证号, 甲段, 乙段, 残钥, _json.dumps(基线, ensure_ascii=False)),
    )
    # 半写：只动甲段已用，绝不动乙段可发
    con.execute(
        "UPDATE 段水位 SET 已用=MAX(已用-1,0), 可发=可发+1 WHERE 段号=?",
        (甲段,),
    )
    _记轨(con, 甲段, "残证半写")
    con.commit()
    行 = rows(con, "SELECT * FROM 禁借证 WHERE 证号=?", (证号,))
    con.close()
    return {"ok": True, "证号": 证号, "残钥": 残钥, "基线": 基线, "行": 行}


def 拉起残证(残钥: str) -> dict:
    """残证半截拉起即禁：禁止假串抬。"""
    con = connect()
    初始化闸(con)
    残 = con.execute("SELECT * FROM 禁借证 WHERE 态='残' AND 残钥=?", (残钥,)).fetchone()
    con.close()
    if not 残:
        return {"ok": False, "错码": 错_残证}
    # 任何借残证之名的串抬都被拒，水位原样不动
    return {"ok": False, "错码": 错_残证, "证号": 残["证号"]}


def 禁借证残清() -> dict:
    """残清：删残证，把甲段水位回滚到残前基线（半写回空）。"""
    con = connect()
    初始化闸(con)
    残 = con.execute("SELECT * FROM 禁借证 WHERE 态='残' ORDER BY rowid LIMIT 1").fetchone()
    if not 残:
        con.close()
        return {"ok": False, "错码": 错_残证}
    import json as _json

    基线 = _json.loads(残["基线"])
    con.execute(
        "UPDATE 段水位 SET 已用=?, 可发=? WHERE 段号=?",
        (基线["甲已用"], 基线["甲可发"], 残["甲段"]),
    )
    _记轨(con, 残["甲段"], "残清回空")
    con.execute("DELETE FROM 禁借证 WHERE 证号=?", (残["证号"],))
    con.commit()
    水 = rows(con, "SELECT * FROM 段水位 ORDER BY 段号")
    con.close()
    return {"ok": True, "证号": 残["证号"], "段水位": 水}


def _全证(con, 甲段: str, 乙段: str):
    return con.execute(
        "SELECT * FROM 禁借证 WHERE 甲段=? AND 乙段=? AND 态='全' ORDER BY rowid DESC LIMIT 1",
        (甲段, 乙段),
    ).fetchone()


def _链全(con, 证) -> bool:
    """沿前证号回溯，链上每张证都须态='全'，断即链不全。"""
    见过 = set()
    cur = 证
    while cur:
        if cur["证号"] in 见过:
            return False
        见过.add(cur["证号"])
        if cur["态"] != "全":
            return False
        if not cur["前证号"]:
            return True
        cur = con.execute("SELECT * FROM 禁借证 WHERE 证号=?", (cur["前证号"],)).fetchone()
        if cur is None:
            return False
    return False


def 邻段回收(甲段: str, 乙段: str) -> dict:
    """甲段回收还址。硬规则：不得抬乙段可发水位；败方错码=邻段串抬。"""
    con = connect()
    try:
        con.execute("PRAGMA busy_timeout=0")  # 真对撞须失败闭，不排队等锁
        初始化闸(con)
        轴 = _闸轴(con)
        if not 轴:
            con.close()
            return {"ok": False, "错码": 错_无闸}
        for s in (甲段, 乙段):
            if not con.execute("SELECT 1 FROM 段水位 WHERE 段号=?", (s,)).fetchone():
                con.close()
                return {"ok": False, "错码": 错_无段}
        if 甲段 == 乙段:
            con.close()
            return {"ok": False, "错码": 错_同段}
        if con.execute("SELECT 1 FROM 禁借证 WHERE 态='残'").fetchone():
            con.close()
            return {"ok": False, "错码": 错_残证}

        证 = _全证(con, 甲段, 乙段)
        if not 证:
            con.close()
            # 无证却回收即串抬嫌疑，败方钉死
            return {"ok": False, "错码": 错_无证 if 轴 == 轴_证链 else 错_串抬}
        # 权威轴=禁借证号链：链不全即拒
        if 轴 == 轴_证链 and not _链全(con, 证):
            con.close()
            return {"ok": False, "错码": 错_链断}

        wb0 = con.execute("SELECT * FROM 段水位 WHERE 段号=?", (乙段,)).fetchone()
        try:
            con.execute("BEGIN IMMEDIATE")
            # 闸锁：真双线程对撞，败方唯一撞键 → 邻段串抬
            con.execute("INSERT INTO 闸锁(锁键,占证号) VALUES('邻段回收',?)", (证["证号"],))
            # 权威轴=匣已用列：以提交前的甲段已用列为锚，只许落本段
            # 甲段回收：已用降、可发升，全部限定段号=甲段，绝不触乙段
            con.execute(
                "UPDATE 段水位 SET 已用=MAX(已用-1,0), "
                "可发=可发+CASE WHEN 已用>0 THEN 1 ELSE 0 END WHERE 段号=?",
                (甲段,),
            )
            _记轨(con, 甲段, "邻段回收")
            wb1 = con.execute("SELECT * FROM 段水位 WHERE 段号=?", (乙段,)).fetchone()
            # 提交前断言（违则回滚）：乙段可发/已用水位一丝不得抬
            if wb1["可发"] != wb0["可发"] or wb1["已用"] != wb0["已用"]:
                con.execute("ROLLBACK")
                con.close()
                return {"ok": False, "错码": 错_串抬}
            con.execute("DELETE FROM 闸锁 WHERE 锁键='邻段回收'")
            con.commit()
        except (sqlite3.OperationalError, sqlite3.IntegrityError):
            # database is locked / 闸锁撞键：真对撞败方，失败闭
            con.rollback()
            con.close()
            return {"ok": False, "错码": 错_锁撞}

        水 = rows(con, "SELECT * FROM 段水位 ORDER BY 段号")
        回 = {w["段号"]: w for w in 水}
        con.close()
        return {
            "ok": True,
            "证号": 证["证号"],
            "权威轴": 轴,
            "甲段": 甲段,
            "乙段": 乙段,
            "甲已用": 回[甲段]["已用"],
            "乙已用": 回[乙段]["已用"],
            "乙可发": 回[乙段]["可发"],
            "段水位": 水,
        }
    except sqlite3.Error:
        # 失败闭兜底：任何并发/库级异常都不许外泄为 500，统一败方钉死
        try:
            con.rollback()
            con.close()
        except sqlite3.Error:
            pass
        return {"ok": False, "错码": 错_锁撞}


def 段自收(段号: str) -> dict:
    """本段自收正例：还的是本段的址，回本段自己的可发，不涉邻段、不需禁借证。"""
    con = connect()
    初始化闸(con)
    if not _闸轴(con):
        con.close()
        return {"ok": False, "错码": 错_无闸}
    if not con.execute("SELECT 1 FROM 段水位 WHERE 段号=?", (段号,)).fetchone():
        con.close()
        return {"ok": False, "错码": 错_无段}
    if con.execute("SELECT 1 FROM 禁借证 WHERE 态='残'").fetchone():
        con.close()
        return {"ok": False, "错码": 错_残证}
    w0 = con.execute("SELECT * FROM 段水位 WHERE 段号=?", (段号,)).fetchone()
    con.execute(
        "UPDATE 段水位 SET 已用=MAX(已用-1,0), "
        "可发=可发+CASE WHEN 已用>0 THEN 1 ELSE 0 END WHERE 段号=?",
        (段号,),
    )
    _记轨(con, 段号, "本段自收")
    con.commit()
    w1 = con.execute("SELECT * FROM 段水位 WHERE 段号=?", (段号,)).fetchone()
    con.close()
    return {"ok": True, "段号": 段号, "已用": w1["已用"], "可发": w1["可发"], "前已用": w0["已用"]}


def 闯邻段闸(甲段: str, 乙段: str) -> dict:
    """对抗入口：直接尝试越段串址（闯闸）。任何写乙段水位的路径都在此被拒闭。"""
    con = connect()
    初始化闸(con)
    if not _闸轴(con):
        con.close()
        return {"ok": False, "错码": 错_无闸}
    for s in (甲段, 乙段):
        if not con.execute("SELECT 1 FROM 段水位 WHERE 段号=?", (s,)).fetchone():
            con.close()
            return {"ok": False, "错码": 错_无段}
    wb0 = con.execute("SELECT * FROM 段水位 WHERE 段号=?", (乙段,)).fetchone()
    # 闯闸动作：试图把甲段回收的额度抬进乙段可发——权威轴拒串抬
    证 = _全证(con, 甲段, 乙段)
    轴 = _闸轴(con)
    if not 证:
        con.close()
        return {"ok": False, "错码": 错_无证 if 轴 == 轴_证链 else 错_串抬}
    if 轴 == 轴_证链 and not _链全(con, 证):
        con.close()
        return {"ok": False, "错码": 错_链断}
    # 唯一写口不允许越段：此处不落任何写，直接失败闭
    con.close()
    return {"ok": False, "错码": 错_串抬, "乙可发未动": wb0["可发"]}


def 导出甲乙已用() -> dict:
    """甲乙已用同屏可翻（含完整水位轨）。"""
    con = connect()
    初始化闸(con)
    水 = rows(con, "SELECT * FROM 段水位 ORDER BY 段号")
    轨 = rows(con, "SELECT * FROM 水位轨 ORDER BY 轨号")
    证 = rows(con, "SELECT 证号,甲段,乙段,前证号,态 FROM 禁借证 ORDER BY rowid")
    轴 = _闸轴(con)
    con.close()
    回 = {w["段号"]: {"已用": w["已用"], "可发": w["可发"], "容量": w["容量"]} for w in 水}
    return {
        "ok": True,
        "权威轴": 轴,
        "甲已用": 回.get("段甲", {}).get("已用"),
        "乙已用": 回.get("段乙", {}).get("已用"),
        "甲乙已用同屏": 回,
        "禁借证有无": len([z for z in 证 if z["态"] == "全"]) > 0,
        "禁借证": 证,
        "水位轨可翻": 轨,
    }


def 闸核位() -> dict:
    """址核位列：甲段已用、乙段已用、禁借证有无。"""
    con = connect()
    初始化闸(con)
    wa = con.execute("SELECT * FROM 段水位 WHERE 段号='段甲'").fetchone()
    wb = con.execute("SELECT * FROM 段水位 WHERE 段号='段乙'").fetchone()
    残 = con.execute("SELECT 1 FROM 禁借证 WHERE 态='残'").fetchone()
    证有 = con.execute("SELECT 1 FROM 禁借证 WHERE 态='全' LIMIT 1").fetchone() is not None
    轴 = _闸轴(con)
    con.close()
    return {
        "权威轴": 轴,
        "甲段已用": wa["已用"] if wa else None,
        "乙段已用": wb["已用"] if wb else None,
        "禁借证有无": 证有,
        "残证": bool(残),
    }


def 装料袋(名: str) -> dict:
    """料袋入口：seg_borrow_ok / seg_borrow_torn。"""
    import json as _json
    from pathlib import Path

    根 = Path(__file__).resolve().parents[4] / "fixtures"
    表 = {"seg_borrow_ok": "seg_borrow_ok.json", "seg_borrow_torn": "seg_borrow_torn.json"}
    if 名 not in 表:
        return {"ok": False, "错码": "禁借无袋"}
    p = 根 / 表[名]
    if not p.exists():
        return {"ok": False, "错码": "禁借无袋"}
    料 = _json.loads(p.read_text(encoding="utf-8"))
    con = connect()
    初始化闸(con)
    for 段 in 料.get("段水位", []):
        con.execute(
            "INSERT INTO 段水位(段号,已用,可发,容量) VALUES(?,?,?,?) "
            "ON CONFLICT(段号) DO UPDATE SET 已用=excluded.已用,可发=excluded.可发,容量=excluded.容量",
            (段["段号"], 段["已用"], 段["可发"], 段["容量"]),
        )
        _记轨(con, 段["段号"], f"料袋/{名}")
    for z in 料.get("禁借证", []):
        con.execute(
            "INSERT INTO 禁借证(证号,甲段,乙段,前证号,态,残钥,基线) VALUES(?,?,?,?,?,?,?)",
            (
                z["证号"], z["甲段"], z["乙段"], z.get("前证号"),
                z.get("态", "全"), z.get("残钥"), z.get("基线"),
            ),
        )
    con.commit()
    水 = rows(con, "SELECT * FROM 段水位 ORDER BY 段号")
    con.close()
    return {"ok": True, "料袋": 名, "段水位": 水}


def 闸卸净() -> None:
    con = connect()
    初始化闸(con)
    for t in ("闸锁", "水位轨", "禁借证", "段水位"):
        con.execute(f"DELETE FROM {t}")
    con.execute("UPDATE 元 SET 值='' WHERE 键='禁借闸'")
    con.execute("UPDATE 元 SET 值='0' WHERE 键='闸序号'")
    con.commit()
    con.close()

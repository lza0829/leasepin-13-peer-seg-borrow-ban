#!/usr/bin/env python3
"""禁借证残写：造半截残证，验证拉起即禁、残清半写回空、无证串抬红。

  python3 -I scripts/禁借证残写.py
"""
from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
os.environ["数据目录"] = tempfile.mkdtemp(prefix="leasepin_torn_")
os.environ.setdefault("预置目录", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures"))

from app import seed  # noqa: E402
from app import service  # noqa: E402
from app.modules.邻段禁借址 import seg_borrow_gate as 闸  # noqa: E402


def main() -> int:
    seed.初始化库()
    # seed 甲乙两段均开
    assert service.开匣划段("段甲")["ok"]
    assert service.开匣划段("段乙")["ok"]
    闸.校准段水位("段甲", 8, 5)
    闸.校准段水位("段乙", 3, 7)
    闸.挂邻段禁借闸(闸.轴_匣列)

    撕 = 闸.撕半禁借证("段甲", "段乙", "残钥-1")
    assert 撕["ok"], 撕
    半 = 闸.导出甲乙已用()["甲乙已用同屏"]
    assert 半["段甲"]["已用"] == 7 and 半["段乙"]["可发"] == 7, "半写只降甲已用，不抬乙可发"
    print("残证半写:", 撕["证号"], "甲已用 8→7，乙可发仍 7")

    拉 = 闸.拉起残证("残钥-1")
    assert not 拉["ok"] and 拉["错码"] == "禁借残证"
    闯 = 闸.邻段回收("段甲", "段乙")
    assert not 闯["ok"] and 闯["错码"] == "禁借残证", "残证未清禁止任何回收"
    print("残证拉起/回收均被拒：禁借残证，无假串抬")

    清 = 闸.禁借证残清()
    assert 清["ok"]
    回 = {w["段号"]: w for w in 清["段水位"]}
    assert 回["段甲"]["已用"] == 8 and 回["段甲"]["可发"] == 5, "半写回空到基线"
    assert 回["段乙"]["可发"] == 7
    print("残清回空：甲已用回 8、可发回 5，乙段未动")

    无证 = 闸.邻段回收("段甲", "段乙")
    assert not 无证["ok"] and 无证["错码"] == "邻段串抬"
    屏 = 闸.导出甲乙已用()["甲乙已用同屏"]
    assert 屏["段乙"]["可发"] == 7 and 屏["段甲"]["已用"] == 8
    print("无证再回收红：邻段串抬，水位原样。")
    print("残写链全程通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

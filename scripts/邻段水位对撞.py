#!/usr/bin/env python3
"""邻段水位对撞：真双线程同时闯邻段回收，须有一方失败闭，败方错码钉死「邻段串抬」。

用独立临时库跑，不碰工程 data-smoke。脚本自带 sys.path，可用 -I 运行：
  python3 -I scripts/邻段水位对撞.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
os.environ["数据目录"] = tempfile.mkdtemp(prefix="leasepin_clash_")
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
    闸.发禁借证("段甲", "段乙")

    结果: list[dict] = []
    栏 = threading.Barrier(2)

    def 闯() -> None:
        栏.wait()
        结果.append(闸.邻段回收("段甲", "段乙"))

    t1 = threading.Thread(target=闯)
    t2 = threading.Thread(target=闯)
    t1.start(); t2.start()
    t1.join(); t2.join()

    assert len(结果) == 2, "两线程都须回执"
    绿 = [r for r in 结果 if r.get("ok")]
    红 = [r for r in 结果 if not r.get("ok")]
    print("绿方:", 绿)
    print("红方:", 红)

    assert len(绿) == 1, "对撞须恰一方成功"
    assert len(红) == 1, "对撞须恰一方失败闭"
    assert 红[0]["错码"] == "邻段串抬", "败方错码钉死邻段串抬"

    屏 = 闸.导出甲乙已用()["甲乙已用同屏"]
    assert 屏["段乙"]["可发"] == 7 and 屏["段乙"]["已用"] == 3, "乙段水位不许串味"
    assert 屏["段甲"]["已用"] == 7, "甲段只掉一次"
    print("对撞通过：一绿一红，乙段可发仍 7，甲已用 7。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

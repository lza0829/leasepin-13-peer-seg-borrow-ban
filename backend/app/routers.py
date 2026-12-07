from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app import service
from app.modules.邻段禁借址 import seg_borrow_gate

api = APIRouter(prefix="/api")


class 划段体(BaseModel):
    段号: str = Field(default="段甲")


class 发现体(BaseModel):
    主机指纹: str = Field(default="机甲")


class 挂闸体(BaseModel):
    轴: str = Field(default=seg_borrow_gate.轴_匣列)


class 两段体(BaseModel):
    甲段: str = Field(default="段甲")
    乙段: str = Field(default="段乙")


class 残证体(BaseModel):
    甲段: str = Field(default="段甲")
    乙段: str = Field(default="段乙")
    残钥: str = Field(default="残钥-1")


class 校准体(BaseModel):
    段号: str
    已用: int
    可发: int


class 料袋体(BaseModel):
    名: str


class 自收体(BaseModel):
    段号: str = Field(default="段甲")


@api.get("/址况览")
def 址况览():
    return service.址况览()


@api.get("/列表/{name}")
def 列表(name: str):
    return service.列表(name)


@api.get("/址核位")
def 址核位():
    return service.址核位()


@api.post("/址面卸净")
def 址面卸净():
    return service.址面卸净()


@api.post("/开匣划段")
def 开匣划段(body: 划段体):
    return service.开匣划段(body.段号)


@api.post("/塞入发现笺")
def 塞入发现笺(body: 发现体):
    return service.塞入发现笺(body.主机指纹)


@api.post("/签发租牒")
def 签发租牒():
    return service.签发租牒()


@api.post("/延牒加代")
def 延牒加代():
    return service.延牒加代()


@api.post("/收牒还址")
def 收牒还址():
    return service.收牒还址()


@api.post("/记入争址阱")
def 记入争址阱():
    return service.记入争址阱()


@api.post("/合阱收址")
def 合阱收址():
    return service.合阱收址()


@api.post("/发址砍半票")
def 发址砍半票():
    return service.发址砍半票()


# —— 邻段禁借闸 ——
@api.post("/挂邻段禁借闸")
def 挂邻段禁借闸(body: 挂闸体):
    return seg_borrow_gate.挂邻段禁借闸(body.轴)


@api.post("/摘邻段禁借闸")
def 摘邻段禁借闸():
    return seg_borrow_gate.摘邻段禁借闸()


@api.post("/发禁借证")
def 发禁借证(body: 两段体):
    return seg_borrow_gate.发禁借证(body.甲段, body.乙段)


@api.post("/撕半禁借证")
def 撕半禁借证(body: 残证体):
    return seg_borrow_gate.撕半禁借证(body.甲段, body.乙段, body.残钥)


@api.post("/拉起残证")
def 拉起残证(body: 残证体):
    return seg_borrow_gate.拉起残证(body.残钥)


@api.post("/禁借证残清")
def 禁借证残清():
    return seg_borrow_gate.禁借证残清()


@api.post("/邻段回收")
def 邻段回收(body: 两段体):
    return seg_borrow_gate.邻段回收(body.甲段, body.乙段)


@api.post("/段自收")
def 段自收(body: 自收体):
    return seg_borrow_gate.段自收(body.段号)


@api.post("/闯邻段闸")
def 闯邻段闸(body: 两段体):
    return seg_borrow_gate.闯邻段闸(body.甲段, body.乙段)


@api.post("/校准段水位")
def 校准段水位(body: 校准体):
    return seg_borrow_gate.校准段水位(body.段号, body.已用, body.可发)


@api.get("/导出甲乙已用")
def 导出甲乙已用():
    return seg_borrow_gate.导出甲乙已用()


@api.post("/装料袋")
def 装料袋(body: 料袋体):
    return seg_borrow_gate.装料袋(body.名)

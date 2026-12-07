import os
import tempfile

# 必须在导入 app 之前钉好独立数据目录，避免污染 data-smoke
_临时 = tempfile.mkdtemp(prefix="leasepin_test_")
os.environ["数据目录"] = _临时

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def _起两匣(client) -> None:
    """seed 甲乙两段均开。"""
    r = client.post("/api/址面卸净")
    assert r.json()["ok"] is True
    assert client.post("/api/开匣划段", json={"段号": "段甲"}).json()["ok"] is True
    assert client.post("/api/开匣划段", json={"段号": "段乙"}).json()["ok"] is True


import pytest  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:
        _起两匣(c)
        yield c

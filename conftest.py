"""
全局 fixture：
- http_client：复用同一个 HttpClient
- token：全局只登录一次，后续所有请求自动携带 Bearer token
- db：数据库连接（双重断言用）
"""
import pytest
from common.http_client import HttpClient
from common.db_utils import DbUtils
from common.config_loader import ConfigLoader
from api.login_api import LoginApi


@pytest.fixture(scope="session")
def http_client():
    return HttpClient()


@pytest.fixture(scope="session")
def token(http_client):
    """
    session 级：整个测试会话只登录一次，拿到 token 并注入到 http_client
    所有 api 共用，避免重复登录
    """
    admin = ConfigLoader.get("admin")
    resp = LoginApi(http_client).login(admin["username"], admin["password"])
    body = resp.json()
    assert body.get("code") == 200, f"全局登录失败: {body}"
    http_client.set_token(body["token"])
    return body["token"]


@pytest.fixture(scope="session")
def db():
    """数据库连接，用例结束后自动关闭。pymysql 未装时跳过依赖它的用例。"""
    try:
        conn = DbUtils()
    except RuntimeError as e:
        pytest.skip(str(e))
    yield conn
    conn.close()

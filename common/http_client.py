"""
HTTP 请求封装：统一 base_url、token 注入、日志、异常处理
所有 api 层都通过它发请求，避免重复写 requests.xxx
"""
import requests
from common.config_loader import ConfigLoader
from common.logger import Logger


class HttpClient:
    def __init__(self):
        self.base_url = ConfigLoader.get("base_url")
        self.session = requests.Session()  # 复用会话，自动携带 cookie
        self.token = None  # 登录后由 conftest 注入

    def set_token(self, token):
        """登录成功后调用，后续请求自动带 Authorization 头"""
        self.token = token

    def request(self, method, path, **kwargs):
        url = self.base_url + path

        # 自动携带鉴权头（RuoYi 格式：Authorization: Bearer <token>）
        headers = kwargs.pop("headers", {})
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        Logger.get().info(f"{method.upper()} {url} | headers={headers} | body={kwargs.get('json') or kwargs.get('params')}")

        try:
            resp = self.session.request(
                method, url, headers=headers, timeout=10, **kwargs
            )
            Logger.get().info(f"响应: {resp.status_code} | {resp.text[:500]}")
            return resp
        except Exception as e:
            Logger.get().error(f"请求异常: {e}")
            raise

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def put(self, path, **kwargs):
        return self.request("PUT", path, **kwargs)

    def delete(self, path, **kwargs):
        return self.request("DELETE", path, **kwargs)

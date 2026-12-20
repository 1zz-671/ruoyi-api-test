"""
HTTP 请求封装：统一 base_url、token 注入、日志（脱敏）、异常处理
所有 api 层都通过它发请求，避免重复写 requests.xxx
"""
import json
import re
import requests
from common.config_loader import ConfigLoader
from common.logger import Logger

# 需要脱敏的敏感字段（请求体/头/参数/响应中出现即打码）
_SENSITIVE_KEYS = {"password", "passwd", "oldPassword", "newPassword",
                  "Authorization", "token", "secret", "accessKey"}

# JWT pattern：eyJ 开头，三段点分（xxxxx.xxxxx.xxxxx）
_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_\-\.=]+")


def _mask(data):
    """递归脱敏：把 password / token / Authorization 等字段打码"""
    if isinstance(data, dict):
        masked = {}
        for k, v in data.items():
            if k in _SENSITIVE_KEYS:
                masked[k] = "***"
            else:
                masked[k] = _mask(v)
        return masked
    if isinstance(data, (list, tuple)):
        return [_mask(i) for i in data]
    return data


def _mask_response(text):
    """
    响应体脱敏：先尝试解析 JSON 复用 _mask()，非 JSON 用正则兜底把 JWT 打码
    """
    try:
        obj = json.loads(text)
        return json.dumps(_mask(obj), ensure_ascii=False)
    except (ValueError, TypeError):
        # 非 JSON（或截断），用正则把 JWT 打码兜底
        return _JWT_RE.sub("eyJ***", text)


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

        # 请求体脱敏后打日志（password / token 不落地）
        payload = kwargs.get("json") or kwargs.get("params")
        Logger.get().info(
            f"{method.upper()} {url} | headers={_mask(headers)} | body={_mask(payload)}"
        )

        try:
            resp = self.session.request(
                method, url, headers=headers, timeout=10, **kwargs
            )
            # 修复中文乱码：RuoYi 统一返回 UTF-8，requests 默认按 ISO-8859-1 猜测，
            # 直接强制 utf-8（apparent_encoding 经常猜错，反而更糟）
            resp.encoding = "utf-8"
            # 响应脱敏：先尝试解析 JSON 复用 _mask()（能把 token 字段打码），
            # 非 JSON 响应用正则兜底（JWT 形如 eyJxxx.xxx.xxx）
            Logger.get().info(f"响应: {resp.status_code} | {_mask_response(resp.text[:500])}")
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

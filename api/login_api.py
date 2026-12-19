"""
登录接口封装
RuoYi-Vue 登录：POST /login  body: {username, password, code, uuid}
注：演示环境若关闭验证码，可不传 code/uuid
"""
from common.http_client import HttpClient


class LoginApi:
    def __init__(self, client: HttpClient = None):
        self.client = client or HttpClient()

    def login(self, username, password, code=None, uuid=None):
        body = {"username": username, "password": password}
        if code is not None:
            body["code"] = code
            body["uuid"] = uuid
        return self.client.post("/login", json=body)

    def get_info(self):
        """获取当前登录用户信息 GET /getInfo，用于校验 token 有效性"""
        return self.client.get("/getInfo")

    def logout(self):
        return self.client.post("/logout")

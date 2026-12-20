"""
登录接口用例：数据驱动 + Allure 报告标记
修复点（据评审）：
1. 登录成功的 token 不再用 contains(token, "") 恒真断言，改为非空 + /getInfo 验证有效性
2. Allure 描述用脱敏数据（不再把 password: admin123 原样写进报告）
3. 登录用例使用独立 HttpClient，不污染共享 session 的 token
"""
import pytest
import allure
from api.login_api import LoginApi
from common.yaml_reader import load_cases
from common.assert_util import Assert
from common.http_client import HttpClient, _mask

cases = load_cases("login_cases.yaml")


@allure.epic("RuoYi-Vue 接口自动化")
@allure.feature("登录模块")
class TestLogin:

    @allure.story("登录正向/异常场景")
    @allure.title("{case_name}")
    @pytest.mark.parametrize("case_name, data, expect, xfail", cases)
    def test_login(self, http_client, case_name, data, expect, xfail):
        # 关键：用独立的 HttpClient 发登录请求，避免把测试 token 写进共享 session，
        # 否则后续错误密码/空用户名的请求都会带着 Authorization 头（用例间状态泄漏）
        isolated = HttpClient()
        allure.dynamic.description(f"测试数据(已脱敏): {_mask(data)}")
        api = LoginApi(isolated)
        resp = api.login(data["username"], data["password"])

        # 断言 1：业务返回码
        body = Assert.json_code(resp, expect["code"], msg="登录返回码")

        # 断言 2（正向用例额外）：成功时必须返回 token，且 token 真实可用
        if expect.get("has_token"):
            token = body.get("token", "")
            # 2.1 token 非空（不再用 contains(token, "") 这种恒真断言）
            assert token and len(token) > 10, f"登录成功但 token 为空: {_mask(body)}"
            # 2.2 拿这个 token 调 /getInfo 验证它真实有效（而不只是返回了字符串）
            isolated.set_token(token)
            info_resp = api.get_info()
            info_body = Assert.json_code(info_resp, 200, msg="token 有效性校验(/getInfo)")
            assert info_body.get("user"), "/getInfo 未返回用户信息，token 无效"
            allure.attach(
                str({"token前20位": token[:20] + "***",
                     "登录用户": info_body["user"].get("userName")}),
                name="token 有效性验证",
                attachment_type=allure.attachment_type.TEXT,
            )

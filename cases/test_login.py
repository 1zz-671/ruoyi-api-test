"""
登录接口用例：数据驱动 + Allure 报告标记
修复点：登录成功的 token 不再用 contains(token, "") 恒真断言，
        改为 非空 + 结构合法 + 调用 /getInfo 验证 token 真实有效
"""
import pytest
import allure
from api.login_api import LoginApi
from common.yaml_reader import load_cases
from common.assert_util import Assert

cases = load_cases("login_cases.yaml")


@allure.epic("RuoYi-Vue 接口自动化")
@allure.feature("登录模块")
class TestLogin:

    @allure.story("登录正向/异常场景")
    @allure.title("{case_name}")
    @pytest.mark.parametrize("case_name, data, expect, xfail", cases)
    def test_login(self, http_client, case_name, data, expect, xfail):
        allure.dynamic.description(f"测试数据: {data}")
        api = LoginApi(http_client)
        resp = api.login(data["username"], data["password"])

        # 断言 1：业务返回码
        body = Assert.json_code(resp, expect["code"], msg="登录返回码")

        # 断言 2（正向用例额外）：成功时必须返回 token，且 token 真实可用
        if expect.get("has_token"):
            token = body.get("token", "")
            # 2.1 token 非空（不再用 contains(token, "") 这种恒真断言）
            assert token and len(token) > 10, f"登录成功但 token 为空: {body}"
            # 2.2 拿这个 token 调 /getInfo 验证它真实有效（而不只是返回了字符串）
            http_client.set_token(token)
            info_resp = api.get_info()
            info_body = Assert.json_code(info_resp, 200, msg="token 有效性校验(/getInfo)")
            assert info_body.get("user"), "/getInfo 未返回用户信息，token 无效"
            allure.attach(
                str({"token前20位": token[:20] + "***",
                     "登录用户": info_body["user"].get("userName")}),
                name="token 有效性验证",
                attachment_type=allure.attachment_type.TEXT,
            )

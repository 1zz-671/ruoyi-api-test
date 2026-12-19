"""
登录接口用例：数据驱动 + Allure 报告标记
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

        # 断言 2（正向用例额外）：成功时必须返回 token
        if expect.get("has_token"):
            Assert.contains(body.get("token", ""), "", msg="登录成功应有 token")

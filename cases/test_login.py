"""
登录接口用例：数据驱动 + Allure 报告标记
修复点（据评审 v3）：
1. token 非空 + /getInfo 验证有效性（不再恒真断言）
2. 登录用例使用独立 HttpClient，不污染共享 session 的 token
3. Allure 参数化只传用例名，进用例后再从 YAML 取数据，避免报告 Parameters 带出明文密码
"""
import pytest
import allure
from api.login_api import LoginApi
from common.yaml_reader import load_cases
from common.assert_util import Assert
from common.http_client import HttpClient, _mask

# 用例以索引驱动：参数化只传索引与用例名（不含 data 字典），
# 这样 Allure 报告的 Parameters 里不会出现 password 明文
_cases = load_cases("login_cases.yaml")
_case_params = [pytest.param(i, name, id=name) for i, (name, *_rest) in enumerate(_cases)]


@allure.epic("RuoYi-Vue 接口自动化")
@allure.feature("登录模块")
class TestLogin:

    @allure.story("登录正向/异常场景")
    @allure.title("{case_name}")
    @pytest.mark.parametrize("idx, case_name", _case_params)
    def test_login(self, http_client, idx, case_name):
        # 进用例后再按索引取数据（Allure 不记录这里的局部变量）
        name, data, expect, xfail = _cases[idx]
        isolated = HttpClient()  # 独立 client，不污染共享 session
        allure.dynamic.description(f"测试数据(已脱敏): {_mask(data)}")
        api = LoginApi(isolated)
        resp = api.login(data["username"], data["password"])

        body = Assert.json_code(resp, expect["code"], msg="登录返回码")

        if expect.get("has_token"):
            token = body.get("token", "")
            assert token and len(token) > 10, f"登录成功但 token 为空: {_mask(body)}"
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

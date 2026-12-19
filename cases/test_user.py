"""
用户管理用例：
- 列表查询
- 新增用户：双重断言（接口返回 + MySQL 校验入库）
"""
import time
import pytest
import allure
from api.user_api import UserApi
from common.yaml_reader import load_cases
from common.assert_util import Assert

cases = load_cases("user_cases.yaml")


@allure.epic("RuoYi-Vue 接口自动化")
@allure.feature("用户管理模块")
class TestUser:

    @allure.story("用户列表查询")
    def test_list(self, http_client, token):
        resp = UserApi(http_client).list()
        body = Assert.json_code(resp, 200, msg="用户列表")
        assert "rows" in body, "列表应包含 rows 字段"

    @allure.story("新增用户-数据驱动")
    @allure.title("{case_name}")
    @pytest.mark.parametrize("case_name, data, expect, xfail", cases)
    def test_add_user(self, http_client, token, db, case_name, data, expect, xfail):
        # 已知缺陷用例：预期失败，套件保持绿
        if xfail:
            pytest.xfail(reason=f"已知缺陷：{case_name}（见禅道缺陷单 BUG-001/002）")
        api = UserApi(http_client)
        resp = api.add(data)
        body = Assert.json_code(resp, expect["code"], msg="新增用户返回码")

        # 双重断言：仅对"新增成功"的用例去数据库校验是否入库
        if expect["code"] == 200:
            user_name = data["userName"]
            row = db.query_one(
                "SELECT user_name FROM sys_user WHERE user_name=%s", (user_name,)
            )
            allure.attach(str(row), name="DB查询结果", attachment_type=allure.attachment_type.TEXT)
            Assert.db_field(row, "user_name", user_name, msg="新增入库校验")

            # 清理脏数据，避免重复执行报错
            db.delete("DELETE FROM sys_user WHERE user_name=%s", (user_name,))

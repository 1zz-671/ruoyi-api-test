"""
角色管理用例
"""
import time
import allure
from api.role_api import RoleApi
from common.assert_util import Assert


@allure.epic("RuoYi-Vue 接口自动化")
@allure.feature("角色管理模块")
class TestRole:

    @allure.story("角色列表查询")
    def test_role_list(self, http_client, token):
        resp = RoleApi(http_client).list()
        body = Assert.json_code(resp, 200, msg="角色列表")
        assert "rows" in body

    @allure.story("新增角色并校验入库")
    def test_add_role(self, http_client, token, db):
        role_name = f"测试角色_{int(time.time())}"
        api = RoleApi(http_client)
        # 注意：sys_role.status 非空且无默认值，必须显式传 "0" 正常；
        # 后端保存时遍历 menuIds 数组，必须给空数组否则 NPE
        resp = api.add({
            "roleName": role_name,
            "roleKey": "test",
            "roleSort": "99",
            "status": "0",
            "menuIds": [],
        })
        Assert.json_code(resp, 200, msg="新增角色")

        row = db.query_one(
            "SELECT role_name FROM sys_role WHERE role_name=%s", (role_name,)
        )
        Assert.db_field(row, "role_name", role_name, msg="角色入库校验")
        db.delete("DELETE FROM sys_role WHERE role_name=%s", (role_name,))

"""
角色管理用例：
- 列表查询（分页断言）
- 新增角色并校验入库（唯一角色名 + try/finally 清理 + 优先 API 删除）
- NPE 缺陷复现：缺少 menuIds 时后端返回 500（已知缺陷，strict xfail）
修复点（据评审）：
1. 清理放 finally，优先调被测删除接口
2. 把"缺少 menuIds 时裸 NPE"这个真实缺陷固化为 xfail 复现用例
"""
import time
import uuid
import pytest
import allure
from api.role_api import RoleApi
from common.assert_util import Assert


def _unique_role_name():
    return f"测试角色_{int(time.time())}_{uuid.uuid4().hex[:6]}"


@allure.epic("RuoYi-Vue 接口自动化")
@allure.feature("角色管理模块")
class TestRole:

    @allure.story("角色列表查询")
    @allure.severity(allure.severity_level.NORMAL)
    def test_role_list(self, http_client, token):
        resp = RoleApi(http_client).list(page_size=5)
        body = Assert.json_code(resp, 200, msg="角色列表")
        assert "rows" in body and "total" in body, "列表应含 rows/total"

    @allure.story("新增角色并校验入库")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_add_role(self, http_client, token, db):
        role_name = _unique_role_name()
        api = RoleApi(http_client)
        # sys_role.status 非空且无默认值，必须显式传 "0"；
        # 后端保存时遍历 menuIds 数组，必须给空数组否则 NPE
        resp = api.add({
            "roleName": role_name,
            "roleKey": f"test_{uuid.uuid4().hex[:6]}",
            "roleSort": "99",
            "status": "0",
            "menuIds": [],
        })
        Assert.json_code(resp, 200, msg="新增角色")

        try:
            row = db.query_one(
                "SELECT role_name, status FROM sys_role WHERE role_name=%s", (role_name,)
            )
            Assert.db_field(row, "role_name", role_name, msg="角色入库校验")
            Assert.db_field(row, "status", "0", msg="角色状态校验")
        finally:
            try:
                rid_row = db.query_one("SELECT role_id FROM sys_role WHERE role_name=%s", (role_name,))
                if rid_row:
                    api.delete(rid_row["role_id"])
            except Exception:
                db.delete("DELETE FROM sys_role WHERE role_name=%s", (role_name,))

    @allure.story("缺少 menuIds 时返回 500（已知缺陷：后端裸 NPE）")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.xfail(strict=True, reason="已知缺陷：缺少 menuIds 时后端应返回友好 400，实际抛 NPE 返回 500")
    def test_add_role_without_menuIds(self, http_client, token):
        """
        探索性测试发现：POST /system/role 不传 menuIds 时，
        后端遍历空指针导致裸 NullPointerException，返回 code=500。
        正确行为应是参数校验返回 400/500 带友好 msg。此处固化为 xfail 复现。
        """
        role_name = _unique_role_name()
        api = RoleApi(http_client)
        resp = api.add({
            "roleName": role_name,
            "roleKey": f"test_{uuid.uuid4().hex[:6]}",
            "roleSort": "99",
            "status": "0",
            # 故意不传 menuIds
        })
        body = resp.json()
        # 实际后端抛的是："Cannot read the array length because \"<local4>\" is null"
        # 判断是否为 NPE 类裸异常（而非友好参数校验提示）
        npe_keywords = ["NullPointer", "array length", "because", "Cannot read"]
        is_npe = body.get("code") == 500 and any(k in body.get("msg", "") for k in npe_keywords)
        assert not is_npe, f"后端对缺少 menuIds 的处理不友好（裸 NPE），实际返回: {body}"

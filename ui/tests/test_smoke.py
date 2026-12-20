"""
UI 冒烟用例（PO 模式）：
- 登录主流程
- 新增用户主流程
面试说明：UI 自动化维护成本高，故只覆盖核心冒烟路径
修复（据评审）：新增用户名唯一化，且通过 API 删除清理，避免第二次运行重名失败
"""
import time
import uuid
import pytest
from ui.pages.login_page import LoginPage
from ui.pages.user_page import UserPage
from common.db_utils import DbUtils


@pytest.mark.ui
class TestUISmoke:

    def test_login_success(self, page):
        login = LoginPage(page)
        login.login("admin", "admin123")
        assert login.is_logged_in(), "登录后应跳转到首页"

    def test_add_user_smoke(self, page):
        # 前置：先登录
        LoginPage(page).login("admin", "admin123")
        user = UserPage(page)
        user.goto_user_list()
        user.open_add_dialog()
        # 唯一用户名，避免重复运行重名
        ui_user = f"ui_smoke_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        user.fill_user_form(ui_user, "UI冒烟", "Test@123456")
        user.submit()
        assert user.toast_contains("新增成功"), "应提示新增成功"

        # 清理：通过 DB 直接删除本次冒烟造的用户（UI 不涉及登录态）
        try:
            db = DbUtils()
            db.delete("DELETE FROM sys_user WHERE user_name=%s", (ui_user,))
            db.close()
        except Exception:
            pass  # DB 不可用时静默，UI 冒烟不阻断

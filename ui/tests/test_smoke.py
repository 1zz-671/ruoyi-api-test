"""
UI 冒烟用例（PO 模式）：
- 登录主流程
- 新增用户主流程
面试说明：UI 自动化维护成本高，故只覆盖核心冒烟路径
"""
import pytest
from ui.pages.login_page import LoginPage
from ui.pages.user_page import UserPage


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
        user.fill_user_form("ui_smoke_user", "UI冒烟", "Test@123456")
        user.submit()
        assert user.toast_contains("新增成功"), "应提示新增成功"

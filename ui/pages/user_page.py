"""
Page Object：用户管理页（新增用户主流程）
"""
from playwright.sync_api import Page


class UserPage:
    def __init__(self, page: Page):
        self.page = page

    def goto_user_list(self):
        self.page.goto("http://localhost:80/system/user")

    def open_add_dialog(self):
        """点击 新增 按钮"""
        self.page.get_by_role("button", name="新增").click()

    def fill_user_form(self, username, nickname, password):
        """填写新增用户弹窗表单"""
        # RuoYi 弹窗里第一个用户输入框
        self.page.locator(".el-dialog input[placeholder*='账号'], input[placeholder='请输入用户账号']").first.fill(username)
        self.page.locator("input[placeholder*='昵称']").fill(nickname)
        self.page.locator("input[placeholder*='密码']").fill(password)

    def submit(self):
        self.page.get_by_role("button", name="确 定").click()

    def toast_contains(self, text):
        """RuoYi 操作成功的 message 提示"""
        return self.page.locator(".el-message").filter(has_text=text).is_visible(timeout=3000)

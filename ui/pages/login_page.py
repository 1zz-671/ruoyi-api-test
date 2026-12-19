"""
Page Object：登录页
RuoYi-Vue 登录页结构（基于实际渲染，选择器保持稳定）
"""
from playwright.sync_api import Page


class LoginPage:
    URL = "/login"

    def __init__(self, page: Page, base_url="http://localhost:80"):
        self.page = page
        self.base_url = base_url
        # 选择器：RuoYi 登录框 input 有 placeholder
        self.username_input = page.get_placeholder("用户名 / 账号")
        self.password_input = page.get_placeholder("密码")
        self.login_button = page.get_role("button", name=lambda n: "登 录" in (n or "") or "登录" in (n or ""))

    def goto(self):
        self.page.goto(self.base_url + self.URL)

    def login(self, username, password):
        self.goto()
        self.username_input.fill(username)
        self.password_input.fill(password)
        self.login_button.click()

    def is_logged_in(self):
        """登录成功后通常跳转到 /index 或出现系统名称"""
        return self.page.wait_for_url("**/index**", timeout=5000) is not None or "/index" in self.page.url

"""
Page Object：登录页
RuoYi-Vue 登录页结构（基于实际渲染，选择器保持稳定）
修复（据评审）：name=lambda 改为字符串/正则，避免 Playwright 不识别；base_url 走配置
"""
from playwright.sync_api import Page
from common.config_loader import ConfigLoader


class LoginPage:
    URL = "/login"

    def __init__(self, page: Page):
        self.page = page
        self.base_url = ConfigLoader.get("ui_base_url", "http://localhost:80")
        # 选择器：RuoYi 登录框 input 有 placeholder
        self.username_input = page.get_by_placeholder("用户名 / 账号")
        self.password_input = page.get_by_placeholder("密码")
        # Playwright 的 name 参数传正则，不支持 lambda
        self.login_button = page.get_role("button", name=r"登\s*录")

    def goto(self):
        self.page.goto(self.base_url + self.URL)

    def login(self, username, password):
        self.goto()
        self.username_input.fill(username)
        self.password_input.fill(password)
        self.login_button.click()

    def is_logged_in(self):
        """登录成功后通常跳转到 /index 或出现系统名称"""
        try:
            self.page.wait_for_url("**/index**", timeout=5000)
            return True
        except Exception:
            return "/index" in self.page.url

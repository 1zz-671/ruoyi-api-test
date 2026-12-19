# RuoYi-Vue 接口自动化测试框架

## 项目简介
以开源 **RuoYi-Vue（SpringBoot + Vue 权限后台）** 为被测系统，基于 **Python + Pytest + Requests** 搭建的分层接口自动化回归框架。实现：
- Fixture 全局登录一次获取 token，所有接口自动携带鉴权
- YAML 数据驱动，代码与测试数据分离
- **双重断言**：校验接口返回 + PyMySQL 查询数据库校验数据入库
- Allure 可视化报告，按模块/Story 标记

## 技术栈
Python、Pytest、Requests、Allure、PyMySQL、PyYAML

## 目录结构
```
ruoyi-api-test/
├── api/                # 接口封装层：login_api.py user_api.py role_api.py
├── cases/              # 用例层：test_login.py test_user.py test_role.py
├── common/             # 工具层：http_client / db_utils / yaml_reader / logger / assert_util / config_loader
├── data/               # YAML 测试数据（数据驱动）
├── config/             # 环境配置 base_url / 数据库 / 账号
├── conftest.py         # 全局 fixture：token 复用、db 连接、脏数据清理
├── pytest.ini         # pytest 配置
├── run.py              # 一键执行入口
├── requirements.txt
├── report/             # Allure 报告输出
├── ui/                 # 【拔高】Playwright UI 冒烟（PO 模式）
│   ├── pages/             # login_page / user_page
│   └── tests/test_smoke.py # 登录 + 新增用户主流程冒烟
├── perf/               # 【拔高】JMeter 压测（用户列表梯度并发）
│   ├── user_list_load.jmx
│   └── README.md           # 压测步骤 + 性能小结模板
└── .github/workflows/ci.yml   # 【拔高】push/PR 自动跑 pytest + UI 冒烟
```

## 运行步骤
```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动被测系统 RuoYi-Vue（后端默认 http://localhost:8080），并确认 MySQL 可连
#    修改 config/config.yaml 中的 base_url、mysql 连接、账号密码

# 3. 执行全部用例
python run.py

# 4. 指定模块执行
python run.py cases/test_login.py

# 5. 生成并打开 Allure 报告（需先安装 allure 命令行）
allure generate report/allure-results -o report/allure-report --clean
allure open report/allure-report
```

## 设计亮点（面试重点）
1. **分层思想**：api 封装、cases 用例、common 工具三层解耦，接口变动只改 api 层
2. **fixture 鉴权复用**：session 级登录一次，避免每个用例重复登录
3. **数据驱动**：正向/边界/非法/越权场景全部放 YAML，新增场景无需改代码
4. **双重断言**：接口返回与数据库结果交叉校验，比纯接口断言更能发现问题
5. **脏数据清理**：造数后立即删除 sys_user / sys_role，保证可重复执行

## 可选拔高包

### 1. UI 冒烟（Playwright PO 模式）
```bash
pip install playwright pytest
playwright install chromium      # 首版只装 chromium，避免 webkit 系统依赖阻塞
pytest ui/tests -m ui --tracing=on
```
覆盖登录 + 新增用户主流程。面试可讲：UI 自动化维护成本高，故只做核心冒烟。

### 2. JMeter 压测
见 [perf/README.md](perf/README.md)。用户列表接口梯度并发 5→20→50，输出性能小结。

### 3. GitHub Actions CI
见 `.github/workflows/ci.yml`。push/PR 自动跑 pytest + UI 冒烟，留存 Allure 结果与失败 trace 作为产物，作为简易质量门禁。

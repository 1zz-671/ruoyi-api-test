# RuoYi-Vue 接口自动化测试框架

以开源后台系统 **RuoYi-Vue 3.9.x（Spring Boot + Vue）** 为被测对象，基于 **Python + Pytest + Requests + PyMySQL + Allure** 搭建的分层接口自动化回归框架。

## 被测系统
- **RuoYi-Vue 3.9.3**（Spring Boot 后端 `localhost:8080` + MySQL 8 + Redis 7）
- 测试覆盖：登录鉴权、用户管理、角色管理三个核心模块

## 架构
```
┌─────────────┐   ┌─────────────┐   ┌─────────────┐
│  cases/     │──▶│  api/       │──▶│  common/    │
│  用例层      │   │  接口封装层  │   │  工具层      │
│ (pytest)    │   │ (URL拼装)   │   │ (HTTP/DB/   │
└─────────────┘   └─────────────┘   │  YAML/断言)  │
       │                            └──────┬──────┘
       ▼                                   │
  data/*.yaml 测试数据驱动          ┌──────▼──────┐
                                  │ RuoYi-Vue   │
                                  │ 后端 + MySQL │
                                  └─────────────┘
```
三层解耦：接口变动只改 `api/`，测试数据变动只改 `data/*.yaml`，通用工具只动 `common/`。

## 覆盖范围矩阵

| 模块 | 接口 | 用例数 | 关键覆盖 |
|---|---|---|---|
| 登录 | `POST /login` | 4 | 成功/密码错/空用户名/不存在用户；**token 非空 + /getInfo 有效性验证** |
| 用户 | `GET/POST/PUT/DELETE /system/user` | 12 | 列表字段、新增双重断言、**完整闭环(增→查→改→删)**、**权限边界(无token/伪造token/普通账号403)**、**纵向权限(普通账号访问他人详情被403)**、**批量赋值(Mass Assignment)**、参数校验、重复用户名 |
| 角色 | `GET/POST /system/role` | 3 | 列表字段、新增入库校验、**缺少 menuIds 的 NPE 缺陷复现** |

**总计 19 条用例（15 passed + 4 xfailed），另有 13 条纯工具单测（tests/unit，不依赖被测系统）。**

**双重断言**：每个"新增成功"用例都同时校验 ① 接口返回 code=200 ② PyMySQL 查库确认 user_name/nick_name/status 入库、密码为 BCrypt 密文存储。

## 运行
```bash
# 1. 装依赖（全新 venv）
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt

# 2. 配置：复制模板并填本地值（config.yaml 不入库）
cp config/config.example.yaml config/config.yaml
# 环境变量可覆盖模板中的敏感值（如 RUOYI_ADMIN_PASSWORD / RUOYI_MYSQL_PASSWORD），
# 但仍需存在 config.yaml 文件作为基础配置，不能完全无文件启动。

# 3. 启动被测系统（RuoYi 后端 + MySQL + Redis）后执行
python -m pytest cases -v

# 4. 生成 Allure 报告
python -m pytest cases -v --alluredir=report/allure-results --clean-alluredir
allure generate report/allure-results -o report/allure-report --clean
allure open report/allure-report
```

## 已发现并固化的缺陷（docs/bug-report.md）
| 编号 | 缺陷 | 严重度 |
|---|---|---|
| BUG-001 | 新增用户未校验密码长度，可设置 3 位弱口令 | 次要 |
| BUG-002 | 新增用户未校验手机号格式，可写入纯字母 | 一般 |
| BUG-003 | 新增角色缺少 menuIds 时后端抛裸 NPE 返回 500 | 一般 |
| BUG-004 | 新增用户未忽略请求体 userId，导致用已存在主键 INSERT 时主键冲突（主键可控/主键污染） | 中 |

四条缺陷均以 `strict xfail` 固化：**真实发请求、真实预期失败**，开发修复后自动转 XPASS→PASS。

**安全专项实证**：纵向权限（普通账号无 system:user:query 权限访问用户详情）实测被 403 拦截（后端此项控制有效）；批量赋值测试暴露 BUG-004——新增接口未过滤 userId，会以前端传入的已存在主键触发冲突（影响：自增跳号、占位冲突、绕过预期 ID 生成策略；实际不覆盖既有数据）。

## 工程实践
- **数据隔离**：造数用户名唯一化（时间戳+uuid），`try/finally` 清理，优先调被测删除接口
- **日志脱敏**：password / token / Authorization 全部打码，不落地明文
- **配置安全**：本地 config.yaml 不入库，仓库只留 example 模板，敏感项支持环境变量覆盖
- **CI**：`.github/workflows/ci.yml` 拆两档——框架自测（质量门禁）+ 真实 E2E（需被测系统）

## 边界与不足（诚实说明）
- UI 冒烟（Playwright `ui/`）与压测（JMeter `perf/`）为拔高包，当前未在真实前端页面跑通全绿，**未计入主用例数**
- 真实 E2E 的 CI 因被测系统未部署到云端 runner，仍是演示骨架
- 用例聚焦接口深度与权限边界，未覆盖所有 RuoYi 业务模块（如字典、通知）

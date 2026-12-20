# RuoYi-Vue 接口自动化 — 缺陷清单（禅道格式）

> 缺陷发现方式说明（据评审修正）：
> 以下缺陷最初通过**探索性测试/接口手工调试**发现，随后用自动化用例**固化复现**（xfail 标记），
> 而非宣称"纯由自动化回归发现"。这样证据链更诚实，也便于面试时讲清"探索 + 固化"的完整过程。
> 记录日期：2026-12-16，复核日期：2026-12-21

---

## BUG-001｜新增用户时密码长度不校验

| 字段 | 内容 |
|---|---|
| **缺陷标题** | 新增用户接口未校验密码长度，可设置过短密码 |
| **所属模块** | 系统管理 / 用户管理 |
| **接口** | `POST /system/user` |
| **严重程度** | 次要（安全弱口令风险） |
| **优先级** | 中 |
| **前置条件** | 已登录，获取有效 token |
| **复现步骤** | 1. 携带 admin token 调用 `POST /system/user`<br>2. 请求体传 `{"userName":"t_short","nickName":"t","password":"123"}`<br>3. 观察返回 |
| **预期结果** | 密码长度不足，返回 `code=500`，提示"密码长度不能少于 X 位" |
| **实际结果** | 返回 `code=200`，msg="操作成功"，用户被成功创建（密码仅 3 位） |
| **自动化用例** | `cases/test_user.py::test_add_user[密码长度不足新增失败]`（strict xfail 标记，真实发请求后判定为预期失败） |
| **建议修复** | 在 SysUser 实体 password 字段加 `@Size(min=5, max=20)` 校验注解（**注：RuoYi 注册/修改密码处已有 5~20 位规则，此处新增用户应与之一致，而非评审初稿写的 min=6**） |

---

## BUG-002｜新增用户时手机号格式不校验

| 字段 | 内容 |
|---|---|
| **缺陷标题** | 新增用户接口未校验手机号格式，可写入非法字符 |
| **所属模块** | 系统管理 / 用户管理 |
| **接口** | `POST /system/user` |
| **严重程度** | 一般 |
| **优先级** | 中 |
| **前置条件** | 已登录，获取有效 token |
| **复现步骤** | 1. 携带 admin token 调用 `POST /system/user`<br>2. 请求体传 `{"userName":"t_phone","nickName":"t","password":"Test@123456","phonenumber":"abcdef"}`<br>3. 观察返回 |
| **预期结果** | 手机号格式错误，返回 `code=500`，提示"请输入正确的手机号" |
| **实际结果** | 返回 `code=200`，msg="操作成功"，用户被成功创建（手机号为纯字母） |
| **自动化用例** | `cases/test_user.py::test_add_user[手机号格式错误新增失败]`（strict xfail 标记） |
| **备注** | 源码中 phonenumber 仅有长度校验、无正则格式校验，属上游默认实现的验证缺口 |
| **建议修复** | 在 SysUser 实体 phonenumber 字段加 `@Pattern(regexp = "^1[3-9]\\d{9}$")` 校验注解 |

---

## BUG-003｜新增角色缺少 menuIds 时后端抛裸 NPE（更有价值的真实缺陷）

| 字段 | 内容 |
|---|---|
| **缺陷标题** | `POST /system/role` 不传 menuIds 时，后端遍历空指针抛 NullPointerException，返回裸 500 |
| **所属模块** | 系统管理 / 角色管理 |
| **接口** | `POST /system/role` |
| **严重程度** | 一般（异常处理不友好，但不影响主流程） |
| **优先级** | 中 |
| **前置条件** | 已登录，获取有效 token |
| **复现步骤** | 1. 携带 admin token 调用 `POST /system/role`<br>2. 请求体不传 `menuIds` 字段<br>3. 观察返回 |
| **预期结果** | 参数校验，返回 500 且 msg 为友好提示（如"菜单权限不能为空"） |
| **实际结果** | 后端遍历 menuIds 数组时抛 NullPointerException，返回裸 `code=500`，msg 无业务语义 |
| **自动化用例** | `cases/test_role.py::test_add_role_without_menuIds`（strict xfail 标记） |
| **调试素材** | 从日志可看到修复前后对比：传 `menuIds: []` 后新增正常通过；不传则 NPE。这是真实调试过程的产物，比"会 pytest"更有说服力 |
| **建议修复** | 后端保存角色时对 menuIds 做空集合兜底（`CollUtil.isEmpty(menuIds)` 跳过遍历），并补充参数校验 |

---

## BUG-004｜新增用户未过滤 userId，前端传的主键被直接写入（批量赋值 / Mass Assignment）

| 字段 | 内容 |
|---|---|
| **缺陷标题** | `POST /system/user` 请求体里传 `userId` 会被当作主键写入，绕过数据库自增 |
| **所属模块** | 系统管理 / 用户管理 |
| **接口** | `POST /system/user` |
| **严重程度** | 高（安全：可篡改主键、可能造成主键冲突或覆盖既有数据） |
| **优先级** | 高 |
| **前置条件** | 已登录，获取有效 token |
| **复现步骤** | 1. 携带 admin token 调用 `POST /system/user`<br>2. 请求体传 `{"userName":"x","password":"...","userId":99999}`<br>3. 观察返回并查库 |
| **预期结果** | 后端忽略请求体中的 `userId`，用数据库自增主键写入 |
| **实际结果** | `user_id=99999` 被直接写入主键（绕过自增）。实测 `del_flag`、`user_type` 等字段后端正确忽略，唯独 `userId` 未过滤 |
| **自动化用例** | `cases/test_user.py::test_mass_assignment`（strict xfail 标记） |
| **发现方式** | 批量赋值（过度参数化）安全测试：故意在请求体夹带 `admin`/`delFlag`/`userId`/`roleIds`，逐字段核对落库值 |
| **建议修复** | 后端新增用户实体上对 `userId` 加 `@JsonIgnore`，或在 Service 层显式置空后再插入 |

---

## 备注

- 对比验证：**用户名为空**的场景（`userName=""`）能正确触发后端 `MethodArgumentNotValidException` 返回 500，说明框架校验机制存在，但**密码长度、手机号格式、角色 menuIds、用户 userId 四处校验/兜底缺失**。
- 四条缺陷均已在自动化用例中以 `strict xfail` 标记：真实执行请求、真实预期失败，不阻塞 CI 流水线；开发修复后对应用例将转为 XPASS → PASS。
- 安全专项：`test_horizontal_escalation`（水平越权 IDOR）实测普通账号被 403 拦截、未泄露他人详情，后端此项安全控制有效；`test_mass_assignment` 则暴露了 BUG-004。

"""
用户管理用例：
- 列表查询（增强断言：分页字段 + 总条数）
- 新增用户：双重断言（接口返回 + MySQL 校验入库）
- 完整闭环：新增→查详情→改昵称→删→DB 复核最终状态
- 权限边界：无 token / 伪造 token 访问受保护接口
- 重复用户名、参数非法（msg 关键信息断言）
- xfail 用例真实发请求，并用 pytest.param 单独 strict=True 标记
修复点（据评审）：
1. xfail 不再在发请求前 pytest.xfail()，改为真实执行 + pytest.param(marks=xfail)
2. 数据唯一化（时间戳+uuid），可重复执行不冲突
3. 清理放 try/finally，且优先调 API 删除（DELETE /system/user/{id}）
4. DB 断言不只查 user_name，还核对昵称、状态、密码密文存储
"""
import time
import uuid
import pytest
import allure
from api.user_api import UserApi
from common.yaml_reader import load_cases
from common.assert_util import Assert
from common.http_client import HttpClient, _mask

cases = load_cases("user_cases.yaml")


def _unique_name(prefix="uat"):
    """生成唯一用户名，且总长度 ≤28（RuoYi 限制 user_name ≤30，留余量）"""
    suffix = f"{int(time.time())%1000000:06d}{uuid.uuid4().hex[:4]}"  # 10 位
    name = f"{prefix}_{suffix}"
    return name[:28]


def _expand_placeholders(data):
    """
    展开 data 里的占位符，避免写死值被脏数据污染：
    - ${BAD_PHONE} -> 随机非法手机号串（纯字母，长度不定）
    - ${BAD_EMAIL} -> 非法邮箱
    """
    if not isinstance(data, dict):
        return data
    out = dict(data)
    for k, v in out.items():
        if v == "${BAD_PHONE}":
            out[k] = "abc" + uuid.uuid4().hex[:8]   # 纯字母非法手机号
        elif v == "${BAD_EMAIL}":
            out[k] = "not-an-email" + uuid.uuid4().hex[:4]
    return out


def _build_params():
    """
    把 yaml 数据转成 pytest.param 列表。
    关键（据评审 v3）：参数化只传 (索引, 用例名)，不传 data 字典，
    这样 Allure 报告的 Parameters 里不会出现 password 明文。
    xfail=True 的用例单独打 strict=True 标记，真实执行、预期失败
    """
    params = []
    for idx, (name, data, expect, xfail) in enumerate(cases):
        marks = []
        if xfail:
            marks.append(pytest.mark.xfail(
                strict=True, reason=f"已知缺陷：{name}（见 docs/bug-report.md）"
            ))
        params.append(pytest.param(idx, name, marks=marks, id=name))
    return params


@allure.epic("RuoYi-Vue 接口自动化")
@allure.feature("用户管理模块")
class TestUser:

    @allure.story("用户列表查询")
    @allure.severity(allure.severity_level.NORMAL)
    def test_list(self, http_client, token):
        resp = UserApi(http_client).list(page_size=5)
        body = Assert.json_code(resp, 200, msg="用户列表")
        # 不只是断言有 rows，还要有分页字段
        assert "rows" in body, "列表应包含 rows 字段"
        assert "total" in body, "列表应包含 total 字段"
        assert isinstance(body["rows"], list), "rows 应为数组"
        allure.attach(str({"total": body["total"], "本页条数": len(body["rows"])}),
                     name="分页结果", attachment_type=allure.attachment_type.TEXT)

    @allure.story("新增用户-数据驱动")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.parametrize("idx, case_name", _build_params())
    def test_add_user(self, http_client, token, db, idx, case_name):
        # 进用例后再按索引取数据（Allure 不记录局部变量，避免报告里出现明文密码）
        _name, data, expect, _xfail = cases[idx]
        api = UserApi(http_client)
        # 先展开占位符（${BAD_PHONE} / ${BAD_EMAIL}），避免写死值被脏数据污染
        data = _expand_placeholders(data)
        # 所有带 userName 的用例一律唯一化（含 xfail 用例）：
        # xfail 用例"预期失败"时后端其实可能真的创建成功，写死会残留，重跑时撞"用户已存在"
        if data.get("userName"):
            data = {**data, "userName": _unique_name(data["userName"])}
        user_name = data.get("userName")

        # 关键：发请求 + 断言整体包进 try/finally。
        # xfail 用例断言失败时，后端可能已真的创建了用户，必须在 finally 清理。
        try:
            resp = api.add(data)
            # 先拿返回码；对 xfail 用例这里会因 code=500 != 实际200 而失败→被标记为预期失败
            body = Assert.json_code(resp, expect["code"], msg=f"[{case_name}] 返回码")

            # 错误场景：同时断言 msg 关键信息，避免把任意 500 误判为"参数校验生效"
            if expect.get("code") == 500:
                msg = body.get("msg", "")
                expect_msg = expect.get("msg")
                if expect_msg:
                    assert expect_msg in msg, f"[{case_name}] 错误提示不符：实际 msg={msg}"
                return

            # 正向成功：双重断言 + 完整清理（API 删除优先）
            if expect["code"] == 200:
                row = db.query_one(
                    "SELECT user_name, nick_name, status, password FROM sys_user WHERE user_name=%s",
                    (user_name,),
                )
                allure.attach(str(row), name="DB查询结果", attachment_type=allure.attachment_type.TEXT)
                Assert.db_field(row, "user_name", user_name, msg="用户名入库校验")
                Assert.db_field(row, "nick_name", data.get("nickName"), msg="昵称入库校验")
                Assert.db_field(row, "status", "0", msg="状态默认正常校验")
                # 密码必须是 BCrypt 密文（$2a$ 开头），不能是明文
                pwd = row.get("password", "")
                assert pwd.startswith("$2"), f"密码未加密存储，实际={pwd[:10]}..."
        finally:
            # 无论断言通过/失败/xfail，都按唯一用户名清理本次造的数
            try:
                uid_row = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (user_name,))
                if uid_row:
                    api.delete(uid_row["user_id"])
            except Exception as e:
                allure.attach(str(e), name="API删除异常，兜底清库", attachment_type=allure.attachment_type.TEXT)
                db.delete("DELETE FROM sys_user WHERE user_name=%s", (user_name,))

    @allure.story("用户完整闭环：新增→查→改→删")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_user_lifecycle(self, http_client, token, db):
        api = UserApi(http_client)
        user_name = _unique_name("lifecycle")
        # 1. 新增
        add_body = Assert.json_code(api.add({
            "userName": user_name, "nickName": "闭环原名", "password": "Test@123456",
            "email": "cycle@ruoyi.com", "phonenumber": "13900000001", "status": "0",
        }), 200, msg="闭环-新增")
        try:
            uid = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (user_name,))["user_id"]
            # 2. 查详情（RuoYi 返回结构：用户对象直接在 data 里，无 user 包裹层）
            detail = Assert.json_code(api.get(uid), 200, msg="闭环-查详情")
            assert detail["data"]["userName"] == user_name, "查详情返回的用户名与新增不一致"
            # 3. 改昵称（RuoYi 修改接口校验 userName 必填，必须一并带上）
            Assert.json_code(api.update(uid, {"userName": user_name, "nickName": "闭环改名"}), 200, msg="闭环-改昵称")
            row = db.query_one("SELECT nick_name FROM sys_user WHERE user_id=%s", (uid,))
            Assert.db_field(row, "nick_name", "闭环改名", msg="闭环-昵称已更新")
            # 4. 删除（RuoYi 软删除：del_flag='2'，物理行仍在）
            Assert.json_code(api.delete(uid), 200, msg="闭环-删除")
            row = db.query_one("SELECT del_flag FROM sys_user WHERE user_id=%s", (uid,))
            assert row and row["del_flag"] == "2", f"删除后 del_flag 应为 2，实际={row}"
        finally:
            # 兜底清理
            db.delete("DELETE FROM sys_user WHERE user_name=%s", (user_name,))

    @allure.story("权限边界：无 token / 伪造 token")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_permission_boundary(self, http_client):
        # 临时清空 token，模拟未登录
        saved = http_client.token
        http_client.token = None
        try:
            resp = UserApi(http_client).list()
            # 无 token：RuoYi 返回 401 未认证（HTTP 401 或 code=401）
            assert resp.status_code == 401 or resp.json().get("code") == 401, \
                f"无 token 应被拒绝，实际 status={resp.status_code} body={resp.text[:200]}"
        finally:
            http_client.token = saved

        # 伪造 token
        http_client.token = "fake.token.123"
        try:
            resp = UserApi(http_client).list()
            assert resp.status_code == 401 or resp.json().get("code") == 401, \
                f"伪造 token 应被拒绝，实际 status={resp.status_code} body={resp.text[:200]}"
        finally:
            http_client.token = saved

    @allure.story("重复用户名新增失败")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_duplicate_username(self, http_client, token, db):
        """
        重复用户名：先用唯一名造一个用户，再用同样名字新增，应返回 500"已存在"
        清理：最后统一删掉这个用户
        """
        api = UserApi(http_client)
        user_name = _unique_name("dup")
        try:
            # 第一次：新增成功
            Assert.json_code(api.add({
                "userName": user_name, "nickName": "重复名", "password": "Test@123456",
                "email": "dup@ruoyi.com", "phonenumber": "13800000099", "status": "0",
            }), 200, msg="重复-首次新增")
            # 第二次：同名再新增，应被拒绝
            resp = api.add({
                "userName": user_name, "nickName": "重复名2", "password": "Test@123456",
            })
            body = Assert.json_code(resp, 500, msg="重复用户名应返回500")
            assert "已存在" in body.get("msg", ""), f"重复用户名提示不符: {body.get('msg')}"
        finally:
            uid_row = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (user_name,))
            if uid_row:
                api.delete(uid_row["user_id"])

    @allure.story("权限边界：普通账号访问管理接口应被拒绝(403)")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_normal_user_forbidden(self, http_client, token):
        """
        授权校验：创建一个普通只读账号（无新增用户权限），
        用它的 token 调 POST /system/user/add，应返回 403（无权限）
        清理：删掉这个普通账号
        """
        from api.login_api import LoginApi
        api = UserApi(http_client)
        norm_user = _unique_name("normal")
        try:
            # 用 admin 造一个普通账号
            Assert.json_code(api.add({
                "userName": norm_user, "nickName": "普通账号", "password": "Test@123456",
                "email": "normal@ruoyi.com", "phonenumber": "13800000088", "status": "0",
            }), 200, msg="造普通账号")
            # 普通账号登录（独立 client，不污染共享 token）
            isolated = HttpClient()
            norm_resp = LoginApi(isolated).login(norm_user, "Test@123456")
            norm_body = norm_resp.json()
            norm_token = norm_body.get("token", "")
            assert norm_token, f"普通账号登录失败: {_mask(norm_body)}"
            isolated.set_token(norm_token)
            # 用普通账号 token 调新增用户接口，应被拒绝
            resp = UserApi(isolated).add({
                "userName": _unique_name("hacked"), "nickName": "越权", "password": "Test@123456",
            })
            body = resp.json()
            # RuoYi 无权限通常返回 403 或 code=403
            assert resp.status_code == 403 or body.get("code") == 403, \
                f"普通账号应被禁止新增用户，实际 status={resp.status_code} body={body}"
        finally:
            from common.db_utils import DbUtils
            db = DbUtils()
            uid_row = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (norm_user,))
            if uid_row:
                api.delete(uid_row["user_id"])
            db.close()

    @allure.story("纵向权限：普通账号访问他人用户详情应返回403")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_vertical_permission_denied(self, http_client, token, db):
        """
        纵向权限测试（RBAC），而非水平越权(IDOR)：
        普通账号 A 没有 system:user:query 权限，调 GET /system/user/{任意id}，
        验证后端是否拦截（应返回 403）。
        注：这里验证的是"无权限角色连用户详情都看不了"的纵向控制，
        不是两个同权限用户之间的水平数据隔离；真正的水平越权需要带
        system:user:query 权限但受部门数据范围限制的角色，属进阶场景。
        """
        from api.login_api import LoginApi
        api = UserApi(http_client)
        target_b = _unique_name("targetB")
        norm_a = _unique_name("normalA")
        try:
            # 1. admin 造目标用户 B（普通账号要查的对象）
            Assert.json_code(api.add({
                "userName": target_b, "nickName": "目标B", "password": "Test@123456",
                "email": "b@ruoyi.com", "phonenumber": "13800000077", "status": "0",
            }), 200, msg="造目标用户B")
            b_id = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (target_b,))["user_id"]
            # 2. admin 造普通账号 A（无任何角色权限）
            Assert.json_code(api.add({
                "userName": norm_a, "nickName": "普通A", "password": "Test@123456",
                "email": "a@ruoyi.com", "phonenumber": "13800000066", "status": "0",
            }), 200, msg="造普通账号A")
            # 3. 普通账号 A 登录
            isolated = HttpClient()
            a_token = LoginApi(isolated).login(norm_a, "Test@123456").json().get("token", "")
            assert a_token, f"普通A登录失败"
            isolated.set_token(a_token)
            # 4. A 拿 token 去查任意用户详情（B 的 id），应被 403 拦截
            resp = UserApi(isolated).get(b_id)
            body = resp.json()
            assert resp.status_code == 403 or body.get("code") == 403, \
                f"纵向权限：普通账号A应被禁止查看用户详情，实际 status={resp.status_code} body={body}"
        finally:
            for uname in (target_b, norm_a):
                row = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (uname,))
                if row:
                    try:
                        api.delete(row["user_id"])
                    except Exception:
                        pass

    @allure.story("批量赋值：新增时偷传userId是否被后端忽略")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.xfail(strict=True, reason="已知缺陷BUG-004：RuoYi新增用户未忽略请求体userId,导致主键冲突")
    def test_mass_assignment(self, http_client, token, db):
        """
        过度参数化（Mass Assignment）测试——可无限重跑版：
        新增用户的请求体里故意夹带 userId=1（已存在的管理员主键），
        验证后端是否忽略这个不该由前端决定的字段。
        正确行为：后端忽略请求体 userId，用数据库自增主键，返回 code=200。
        实际缺陷(BUG-004)：后端没有过滤 userId，把 1 当作主键 INSERT，
        因主键已存在而冲突返回 code=500。
        为什么用 userId=1 而不是 99999：
          1 是已存在主键，每次运行都稳定冲突返回 500，不写入任何数据，可无限重跑；
          若用 99999 第一次写入成功、软删除后残留行，第二次运行会因残留主键冲突而"假 xfail"。
        """
        api = UserApi(http_client)
        user_name = _unique_name("mass")
        try:
            resp = api.add({
                "userName": user_name, "nickName": "批量赋值", "password": "Test@123456",
                "email": "mass@ruoyi.com", "phonenumber": "13800000055", "status": "0",
                # 恶意夹带：前端不该传、后端不该接收的字段
                "userId": 1,  # 已存在的 admin 主键，用于稳定复现主键冲突
            })
            # 期望后端忽略 userId 用自增 → code=200；
            # 有缺陷时后端拿 userId=1 去 INSERT → 主键冲突 → code=500 → 预期失败(xfail)
            Assert.json_code(resp, 200, msg="批量赋值-应忽略userId用自增主键")
        finally:
            # 若后端正确处理(code=200自增)，清理掉这个用户；若缺陷(code=500)则无残留
            row = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (user_name,))
            if row:
                try:
                    api.delete(row["user_id"])
                except Exception:
                    pass

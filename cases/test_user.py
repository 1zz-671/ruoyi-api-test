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
    把 yaml 数据转成 pytest.param 列表；
    xfail=True 的用例单独打 strict=True 标记，真实执行、预期失败
    """
    params = []
    for name, data, expect, xfail in cases:
        marks = []
        if xfail:
            marks.append(pytest.mark.xfail(
                strict=True, reason=f"已知缺陷：{name}（见 docs/bug-report.md）"
            ))
        params.append(pytest.param(name, data, expect, marks=marks, id=name))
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
    @pytest.mark.parametrize("case_name, data, expect", _build_params())
    def test_add_user(self, http_client, token, db, case_name, data, expect):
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

    @allure.story("水平越权：普通账号尝试查看他人用户详情")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_horizontal_escalation(self, http_client, token, db):
        """
        水平越权测试（IDOR）：
        造一个目标用户 B（admin 创建），再造普通账号 A 并用 A 的 token
        调 GET /system/user/{B的id}，验证后端是否拦截。
        真实行为两种都可接受：
          - 返回 403（管理接口已拦，普通账号根本看不了任何用户详情）→ 通过
          - 返回 200 且能拿到 B 的 userName → 水平越权成立，记为缺陷
        """
        from api.login_api import LoginApi
        api = UserApi(http_client)
        target_b = _unique_name("targetB")
        norm_a = _unique_name("normalA")
        try:
            # 1. admin 造目标用户 B
            Assert.json_code(api.add({
                "userName": target_b, "nickName": "目标B", "password": "Test@123456",
                "email": "b@ruoyi.com", "phonenumber": "13800000077", "status": "0",
            }), 200, msg="造目标用户B")
            b_id = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (target_b,))["user_id"]
            # 2. admin 再造普通账号 A
            Assert.json_code(api.add({
                "userName": norm_a, "nickName": "普通A", "password": "Test@123456",
                "email": "a@ruoyi.com", "phonenumber": "13800000066", "status": "0",
            }), 200, msg="造普通账号A")
            # 3. 普通账号 A 登录
            isolated = HttpClient()
            a_token = LoginApi(isolated).login(norm_a, "Test@123456").json().get("token", "")
            assert a_token, f"普通A登录失败"
            isolated.set_token(a_token)
            # 4. A 拿 token 去查 B 的详情
            resp = UserApi(isolated).get(b_id)
            body = resp.json()
            # 期望：要么被 403 拦截，要么后端返回的 data 里不含 B 的敏感信息
            blocked = resp.status_code == 403 or body.get("code") == 403
            leaked = body.get("code") == 200 and body.get("data", {}).get("userName") == target_b
            assert blocked or not leaked, \
                f"水平越权：普通账号A能查到目标用户B详情(IDOR成立) status={resp.status_code} body={body}"
        finally:
            for uname in (target_b, norm_a):
                row = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (uname,))
                if row:
                    try:
                        api.delete(row["user_id"])
                    except Exception:
                        pass

    @allure.story("批量赋值：新增时偷传敏感字段是否被后端接收")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.xfail(strict=True, reason="已知缺陷BUG-004：RuoYi新增用户未过滤userId,前端传的主键被直接写入")
    def test_mass_assignment(self, http_client, token, db):
        """
        过度参数化（Mass Assignment）测试：
        新增用户的请求体里偷偷传 admin=true / delFlag=1 / userId=99999 / roleIds=[1]，
        验证后端是否忽略这些不该由前端决定的字段。
        已发现真实缺陷 BUG-004：RuoYi 后端未过滤 userId，
        请求体里的 userId=99999 被直接写入主键（绕过自增）。
        （del_flag / user_type 字段后端正确忽略，只有 userId 被恶意写入）
        """
        api = UserApi(http_client)
        user_name = _unique_name("mass")
        try:
            resp = api.add({
                "userName": user_name, "nickName": "批量赋值", "password": "Test@123456",
                "email": "mass@ruoyi.com", "phonenumber": "13800000055", "status": "0",
                # 恶意夹带：前端不该传、后端不该接收的字段
                "admin": True, "delFlag": "1", "userId": 99999, "roleIds": [1],
            })
            Assert.json_code(resp, 200, msg="批量赋值-新增")
            # 校验：这些恶意字段有没有被落到库里（sys_user 无 admin 列，
            # admin 身份由后端按 user_id=1 判断；故校验真实存在的可篡改列：del_flag / user_type / user_id）
            row = db.query_one(
                "SELECT del_flag, user_type, user_id FROM sys_user WHERE user_name=%s", (user_name,)
            )
            assert row, "新增后库中应存在该用户"
            assert row["del_flag"] == "0", f"批量赋值：del_flag 被恶意写成 1! {row}"
            assert row["user_type"] == "00", f"批量赋值：user_type 被恶意改写! {row}"
            # userId 不应被请求体里的 99999 覆盖（应是自增真实 id）
            assert row["user_id"] != 99999, f"批量赋值：userId 被篡改! {row}"
        finally:
            row = db.query_one("SELECT user_id FROM sys_user WHERE user_name=%s", (user_name,))
            if row:
                try:
                    api.delete(row["user_id"])
                except Exception:
                    pass

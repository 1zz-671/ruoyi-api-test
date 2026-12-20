"""
纯工具单测（不依赖被测系统）：
- _mask 脱敏
- _mask_response 响应脱敏
- _expand_placeholders 占位符展开
- 断言工具 json_code / db_field
- YAML 数据可解析
这些用例在任何环境都能跑，作为 CI 的真实质量门禁。
"""
import json
import pytest
from common.http_client import _mask, _mask_response
from common.assert_util import Assert
from cases.test_user import _expand_placeholders, _unique_name
from common.yaml_reader import load_cases


class TestMask:
    def test_mask_password(self):
        assert _mask({"password": "admin123"}) == {"password": "***"}

    def test_mask_token_field(self):
        assert _mask({"token": "eyJxxx"}) == {"token": "***"}

    def test_mask_nested(self):
        data = {"a": {"password": "x", "b": 1}, "c": [{"token": "t"}]}
        out = _mask(data)
        assert out["a"]["password"] == "***"
        assert out["c"][0]["token"] == "***"
        assert out["a"]["b"] == 1

    def test_mask_response_json(self):
        resp = '{"code":200,"token":"eyJxxxxx","msg":"ok"}'
        assert "eyJxxxxx" not in _mask_response(resp)
        assert "***" in _mask_response(resp)

    def test_mask_response_jwt_regex(self):
        # 非 JSON 响应，JWT 正则兜底
        text = "login success token=eyJhbGciOiJIUzUxMiJ9.xxxxx.yyyyy"
        out = _mask_response(text)
        assert "eyJ***" in out


class TestPlaceholders:
    def test_bad_phone(self):
        out = _expand_placeholders({"phonenumber": "${BAD_PHONE}", "x": 1})
        assert out["phonenumber"].startswith("abc")
        assert out["x"] == 1

    def test_no_placeholder_passthrough(self):
        out = _expand_placeholders({"userName": "abc"})
        assert out["userName"] == "abc"

    def test_unique_name_length(self):
        # RuoYi user_name ≤30，唯一化生成的名字必须 ≤28
        for _ in range(5):
            assert len(_unique_name("test_user")) <= 28


class TestAssert:
    def test_json_code_ok(self):
        class FakeResp:
            def json(self):
                return {"code": 200, "msg": "ok"}
        body = Assert.json_code(FakeResp(), 200)
        assert body["msg"] == "ok"

    def test_json_code_raises(self):
        class FakeResp:
            def json(self):
                return {"code": 500, "msg": "err"}
        with pytest.raises(AssertionError):
            Assert.json_code(FakeResp(), 200)

    def test_db_field(self):
        Assert.db_field({"a": "v"}, "a", "v", msg="")  # 不抛异常即通过
        with pytest.raises(AssertionError):
            Assert.db_field({"a": "v"}, "a", "other")


class TestYamlData:
    def test_login_cases_parsed(self):
        cases = load_cases("login_cases.yaml")
        assert len(cases) >= 4
        # 每条都是 4 元组
        for name, data, expect, xfail in cases:
            assert isinstance(name, str)
            assert "code" in expect

    def test_user_cases_parsed(self):
        cases = load_cases("user_cases.yaml")
        assert len(cases) >= 5

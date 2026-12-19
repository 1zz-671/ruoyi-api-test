"""
通用断言：统一封装常用断言方式，让用例层更简洁
"""
import json


class Assert:
    @staticmethod
    def equals(actual, expect, msg=""):
        assert actual == expect, f"{msg} 期望={expect} 实际={actual}"

    @staticmethod
    def code(resp, expect_code=200, msg=""):
        """断言 HTTP 状态码"""
        assert resp.status_code == expect_code, f"{msg} HTTP状态码={resp.status_code}"

    @staticmethod
    def json_code(resp, expect=200, msg=""):
        """
        断言 RuoYi 业务返回码（通常在 json 的 code 字段）
        RuoYi 统一响应格式：{"code": 200, "msg": "操作成功", "data": ...}
        """
        body = resp.json()
        assert body.get("code") == expect, f"{msg} 业务码={body.get('code')} msg={body.get('msg')}"
        return body

    @staticmethod
    def contains(field, substr, msg=""):
        assert substr in str(field), f"{msg} '{field}' 不包含 '{substr}'"

    @staticmethod
    def db_field(db_row, field, expect, msg=""):
        """数据库字段校验（双重断言第二部分）"""
        actual = db_row.get(field) if db_row else None
        assert actual == expect, f"{msg} 库表字段 {field}={actual} 期望={expect}"

"""
用户管理接口封装（RuoYi-Vue /system/user）
"""
from common.http_client import HttpClient


class UserApi:
    def __init__(self, client: HttpClient = None):
        self.client = client or HttpClient()

    def list(self, page_num=1, page_size=10, **params):
        """GET /system/user/list 用户分页列表"""
        return self.client.get(
            "/system/user/list",
            params={"pageNum": page_num, "pageSize": page_size, **params},
        )

    def get(self, user_id):
        """GET /system/user/{id} 用户详情"""
        return self.client.get(f"/system/user/{user_id}")

    def add(self, user_data: dict):
        """POST /system/user 新增用户"""
        return self.client.post("/system/user", json=user_data)

    def update(self, user_id, user_data: dict):
        """PUT /system/user 修改用户"""
        user_data["userId"] = user_id
        return self.client.put("/system/user", json=user_data)

    def delete(self, user_id):
        """DELETE /system/user/{id} 删除用户"""
        return self.client.delete(f"/system/user/{user_id}")

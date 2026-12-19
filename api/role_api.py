"""
角色管理接口封装（RuoYi-Vue /system/role）
"""
from common.http_client import HttpClient


class RoleApi:
    def __init__(self, client: HttpClient = None):
        self.client = client or HttpClient()

    def list(self, page_num=1, page_size=10, **params):
        return self.client.get(
            "/system/role/list",
            params={"pageNum": page_num, "pageSize": page_size, **params},
        )

    def add(self, role_data: dict):
        return self.client.post("/system/role", json=role_data)

    def update(self, role_id, role_data: dict):
        role_data["roleId"] = role_id
        return self.client.put("/system/role", json=role_data)

    def delete(self, role_id):
        return self.client.delete(f"/system/role/{role_id}")

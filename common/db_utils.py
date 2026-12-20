"""
MySQL 工具：用于"双重断言"中校验数据是否正确入库
注意：pymysql 为可选依赖，未安装时数据库校验用例会优雅跳过，
      但不影响纯接口用例（如登录）的收集与执行。
"""
try:
    import pymysql
    _PYMYSQL_AVAILABLE = True
except ImportError:  # pragma: no cover
    pymysql = None
    _PYMYSQL_AVAILABLE = False

from common.config_loader import ConfigLoader
from common.logger import Logger


class DbUtils:
    def __init__(self):
        if not _PYMYSQL_AVAILABLE:
            raise RuntimeError(
                "pymysql 未安装，数据库校验功能不可用。请执行 pip install pymysql"
            )
        cfg = ConfigLoader.get("mysql")
        self.conn = pymysql.connect(
            host=cfg["host"],
            port=cfg["port"],
            user=cfg["user"],
            password=cfg["password"],
            database=cfg["database"],
            charset=cfg.get("charset", "utf8mb4"),
            cursorclass=pymysql.cursors.DictCursor,  # 返回字典形式，便于按字段取值
            autocommit=True,  # 关键：关闭事务快照，否则 REPEATABLE READ 下看不到后端刚提交的数据
        )

    def query_one(self, sql, args=None):
        """查询单条，返回 dict"""
        with self.conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchone()

    def query_all(self, sql, args=None):
        with self.conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()

    def delete(self, sql, args=None):
        """清理测试造的脏数据，用完即删"""
        try:
            with self.conn.cursor() as cur:
                rows = cur.execute(sql, args)
            self.conn.commit()
            return rows
        except Exception as e:
            self.conn.rollback()
            Logger.get().error(f"DB 清理失败: {e}")
            return 0

    def close(self):
        self.conn.close()


if __name__ == "__main__":
    db = DbUtils()
    print(db.query_one("SELECT user_id, user_name FROM sys_user LIMIT 1"))
    db.close()

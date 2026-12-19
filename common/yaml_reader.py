"""
YAML 读取工具：加载 data/ 目录下的测试数据文件
"""
import os
import yaml
from common.config_loader import BASE_DIR

DATA_DIR = os.path.join(BASE_DIR, "data")


def read_yaml(filename):
    """读取 data 目录下的 yaml 文件，返回字典/列表"""
    path = os.path.join(DATA_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_cases(filename):
    """
    数据驱动专用：读取用例数据，返回 [(case_name, payload, expect, xfail), ...]
    yaml 结构见 data/*.yaml
    """
    data = read_yaml(filename)
    cases = []
    for item in data:
        # 每个用例：name（用例名）、data（请求参数）、expect（期望）、xfail（已知缺陷标记）
        cases.append((
            item["name"],
            item.get("data", {}),
            item.get("expect", {}),
            item.get("xfail", False),
        ))
    return cases


if __name__ == "__main__":
    print(read_yaml("login_cases.yaml"))

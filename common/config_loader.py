"""
配置加载工具：统一读取 config/config.yaml
"""
import os
import yaml

# 项目根目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ConfigLoader:
    """读取项目配置（单例，避免重复解析 yaml）"""

    _config = None

    @classmethod
    def load(cls):
        if cls._config is None:
            path = os.path.join(BASE_DIR, "config", "config.yaml")
            with open(path, "r", encoding="utf-8") as f:
                cls._config = yaml.safe_load(f)
        return cls._config

    @classmethod
    def get(cls, key, default=None):
        return cls.load().get(key, default)


if __name__ == "__main__":
    print(ConfigLoader.load())

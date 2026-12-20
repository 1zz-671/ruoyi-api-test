"""
配置加载工具：统一读取 config/config.yaml
- 本地 config.yaml 不入库（被 .gitignore 排除），仓库只保留 config.example.yaml
- 所有敏感项均可用环境变量覆盖，便于 CI / 不同环境切换
"""
import os
import yaml

# 项目根目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _deep_override(cfg, env_prefix, mapping):
    """
    用环境变量覆盖 yaml 配置中的敏感项
    mapping: { 环境变量名: (section, key) }
    """
    for env_name, (section, key) in mapping.items():
        env_val = os.environ.get(env_name)
        if env_val is not None:
            if section not in cfg:
                cfg[section] = {}
            cfg[section][key] = env_val
    return cfg


class ConfigLoader:
    """读取项目配置（单例，避免重复解析 yaml）"""

    _config = None

    @classmethod
    def load(cls):
        if cls._config is None:
            path = os.path.join(BASE_DIR, "config", "config.yaml")
            if not os.path.exists(path):
                raise RuntimeError(
                    f"未找到配置文件 {path}。\n"
                    f"请复制 config/config.example.yaml 为 config/config.yaml 并填写本地值，"
                    f"或通过环境变量 RUOYI_BASE_URL / RUOYI_MYSQL_HOST / RUOYI_ADMIN_PASSWORD 等注入。"
                )
            with open(path, "r", encoding="utf-8") as f:
                cls._config = yaml.safe_load(f)

            # 环境变量覆盖（敏感项优先走环境变量，不落盘）
            _deep_override(cls._config, "RUOYI_", {
                "RUOYI_BASE_URL": ("__root__", "base_url"),
                "RUOYI_ADMIN_USERNAME": ("admin", "username"),
                "RUOYI_ADMIN_PASSWORD": ("admin", "password"),
                "RUOYI_MYSQL_HOST": ("mysql", "host"),
                "RUOYI_MYSQL_PORT": ("mysql", "port"),
                "RUOYI_MYSQL_USER": ("mysql", "user"),
                "RUOYI_MYSQL_PASSWORD": ("mysql", "password"),
                "RUOYI_MYSQL_DATABASE": ("mysql", "database"),
            })
            # 处理 __root__ 这种特殊 section
            if "__root__" in cls._config:
                for k, v in cls._config["__root__"].items():
                    cls._config[k] = v
                del cls._config["__root__"]
        return cls._config

    @classmethod
    def get(cls, key, default=None):
        return cls.load().get(key, default)


if __name__ == "__main__":
    print(ConfigLoader.load())

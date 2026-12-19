"""
日志工具：统一输出到控制台 + 文件
"""
import os
import logging
from common.config_loader import BASE_DIR

LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)


class Logger:
    _logger = None

    @classmethod
    def get(cls, name="ruoyi-test"):
        if cls._logger is not None:
            return cls._logger

        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)

        fmt = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # 控制台输出
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        logger.addHandler(sh)

        # 文件输出
        fh = logging.FileHandler(
            os.path.join(LOG_DIR, "test_run.log"), encoding="utf-8"
        )
        fh.setFormatter(fmt)
        logger.addHandler(fh)

        cls._logger = logger
        return logger


if __name__ == "__main__":
    Logger.get().info("日志初始化成功")

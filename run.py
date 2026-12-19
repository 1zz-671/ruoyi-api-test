"""
一键执行入口：
  python run.py            # 跑全部用例并生成 Allure 结果
  python run.py --cases cases/test_login.py   # 指定模块
查看报告：
  allure generate report/allure-results -o report/allure-report --clean
  allure open report/allure-report
"""
import sys
import pytest

if __name__ == "__main__":
    # 默认跑 cases 目录；可命令行传指定文件
    cases_path = sys.argv[1] if len(sys.argv) > 1 else "cases"

    args = [
        cases_path,
        "-v",
        "--alluredir=report/allure-results",
        "--clean-alluredir",
    ]
    sys.exit(pytest.main(args))

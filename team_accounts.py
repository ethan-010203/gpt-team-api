#!/usr/bin/env python3
"""账户列表脚本：查询当前 Access Token 可访问的全部 Team 账户，便于确认 account_id 和团队基本信息。"""

import os
import sys

from team_at_tool import main


def run() -> int:
    at = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ACCESS_TOKEN")
    argv = ["accounts"]
    if at:
        argv = ["--at", at, "accounts"]
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(run())

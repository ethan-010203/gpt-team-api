#!/usr/bin/env python3
"""Token 信息脚本：解析当前 Access Token，输出邮箱、用户 ID、关联账户 ID、计划类型和过期时间等信息。"""

import os
import sys

from team_at_tool import main


def run() -> int:
    at = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ACCESS_TOKEN")
    argv = ["token-info"]
    if at:
        argv = ["--at", at, "token-info"]
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(run())

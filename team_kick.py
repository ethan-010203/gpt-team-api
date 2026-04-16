#!/usr/bin/env python3
"""踢出成员脚本：根据邮箱自动查找当前 Team 中对应的已加入成员，并将其移除。"""

import sys

from team_at_tool import main

# 要踢出 Team 的成员邮箱。
# 可以直接修改这里，然后运行脚本；如果命令行传了邮箱，则优先使用命令行参数。
TARGET_EMAIL = "nciui97091628@hotmail.com"


def run() -> int:
    email = sys.argv[1] if len(sys.argv) > 1 else TARGET_EMAIL
    account_id = sys.argv[2] if len(sys.argv) > 2 else None

    if not email:
        print("用法: python api-request/team_kick.py <email> [account_id]", file=sys.stderr)
        return 1

    argv = ["delete-member-by-email", "--email", email]
    if account_id:
        argv.extend(["--account-id", account_id])
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(run())

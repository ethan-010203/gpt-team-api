#!/usr/bin/env python3
"""邀请成员脚本：向当前 Team 发送邀请，把指定邮箱添加到 Team 的待加入列表中。"""

import sys

from team_at_tool import main

# 要邀请加入 Team 的邮箱。
# 可以直接修改这里，然后运行脚本；如果命令行传了邮箱，则优先使用命令行参数。
TARGET_EMAIL = "nciui97091628@hotmail.com"


def run() -> int:
    email = sys.argv[1] if len(sys.argv) > 1 else TARGET_EMAIL
    account_id = sys.argv[2] if len(sys.argv) > 2 else None

    if not email:
        print("用法: python api-request/team_invite.py <email> [account_id]", file=sys.stderr)
        return 1

    argv = ["add-member", "--email", email]
    if account_id:
        argv.extend(["--account-id", account_id])
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(run())

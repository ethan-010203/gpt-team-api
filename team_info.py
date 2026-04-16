#!/usr/bin/env python3
"""团队信息脚本：读取配置中的 account_id 或手动传入 account_id，查询 Team 名称、订阅、成员数等基础信息。"""

import os
import sys

from team_at_tool import main


def run() -> int:
    account_id = sys.argv[1] if len(sys.argv) > 1 else None
    max_members = sys.argv[2] if len(sys.argv) > 2 else "6"

    argv = ["info", "--max-members", max_members]
    if account_id:
        argv.extend(["--account-id", account_id])
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(run())

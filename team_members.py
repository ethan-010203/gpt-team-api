#!/usr/bin/env python3
"""成员列表脚本：查询当前 Team 的已加入成员和待接受邀请成员，方便后续邀请、踢人或撤回邀请。"""

import os
import sys

from team_at_tool import main


def run() -> int:
    account_id = sys.argv[1] if len(sys.argv) > 1 else None

    argv = ["members"]
    if account_id:
        argv.extend(["--account-id", account_id])
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(run())

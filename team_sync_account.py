#!/usr/bin/env python3
"""同步账户脚本：根据配置里的 AT 获取可用 Team 账户，并把选中的 account_id 写回 config.json 供后续脚本复用。"""

import os
import sys

from team_at_tool import main


def run() -> int:
    at = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ACCESS_TOKEN")
    account_id = sys.argv[2] if len(sys.argv) > 2 else None

    argv = ["sync-account"]
    if at:
        argv = ["--at", at, "sync-account"]
    if account_id:
        argv.extend(["--account-id", account_id])
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(run())

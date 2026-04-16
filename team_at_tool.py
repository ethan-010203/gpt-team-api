#!/usr/bin/env python3
"""核心工具脚本：使用配置中的 AT 或命令行传入的 AT，直接请求 ChatGPT Team 接口并执行查询、邀请、踢人、撤邀等操作。"""

import argparse
import asyncio
import base64
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from curl_cffi.requests import AsyncSession


DEFAULT_BASE_URL = "https://chatgpt.com/backend-api"
DEFAULT_CONFIG_PATH = Path(__file__).with_name("config.json")


class CLIError(Exception):
    pass


def b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def decode_jwt_payload(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise CLIError("AT 不是合法的 JWT 格式")
    try:
        return json.loads(b64url_decode(parts[1]).decode("utf-8"))
    except Exception as exc:
        raise CLIError(f"AT 解析失败: {exc}") from exc


def parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        return None


def format_dt(value: Optional[datetime]) -> Optional[str]:
    if not value:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def token_summary(token: str) -> dict[str, Any]:
    payload = decode_jwt_payload(token)
    profile = payload.get("https://api.openai.com/profile", {})
    auth = payload.get("https://api.openai.com/auth", {})
    exp = payload.get("exp")
    exp_dt = datetime.fromtimestamp(exp, tz=timezone.utc) if exp else None
    now = datetime.now(timezone.utc)
    return {
        "email": profile.get("email"),
        "user_id": auth.get("user_id"),
        "chatgpt_account_id": auth.get("chatgpt_account_id"),
        "chatgpt_plan_type": auth.get("chatgpt_plan_type"),
        "expires_at": format_dt(exp_dt),
        "is_expired": bool(exp_dt and exp_dt <= now),
    }


def print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def 输出账户(account: dict[str, Any]) -> dict[str, Any]:
    return {
        "账户ID": account.get("account_id"),
        "团队名称": account.get("name"),
        "计划类型": account.get("plan_type"),
        "账户角色": account.get("account_user_role"),
        "订阅计划": account.get("subscription_plan"),
        "到期时间": account.get("expires_at"),
        "有效订阅": account.get("has_active_subscription"),
    }


def 输出成员(member: dict[str, Any]) -> dict[str, Any]:
    return {
        "用户ID": member.get("user_id"),
        "邮箱": member.get("email"),
        "名称": member.get("name"),
        "角色": member.get("role"),
        "加入时间": member.get("added_at"),
        "状态": "已加入" if member.get("status") == "joined" else "待接受邀请",
    }


def 输出团队信息(team: dict[str, Any]) -> dict[str, Any]:
    return {
        "账户ID": team.get("account_id"),
        "团队名称": team.get("team_name"),
        "计划类型": team.get("plan_type"),
        "订阅计划": team.get("subscription_plan"),
        "到期时间": team.get("expires_at"),
        "有效订阅": team.get("has_active_subscription"),
        "账户角色": team.get("account_user_role"),
        "当前成员数": team.get("current_members"),
        "待接受邀请数": team.get("pending_invites"),
        "占用席位数": team.get("occupied_slots"),
        "最大成员数": team.get("max_members"),
        "设备代码验证已开启": team.get("device_code_auth_enabled"),
    }


def load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise CLIError(f"配置文件读取失败: {exc}") from exc


def save_config(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def select_team_account(
    accounts: list[dict[str, Any]],
    preferred_account_id: Optional[str] = None,
) -> tuple[dict[str, Any], str]:
    if not accounts:
        raise CLIError("这个 AT 下没有可用的 Team 账户")

    if preferred_account_id:
        for account in accounts:
            if account["account_id"] == preferred_account_id:
                return account, "preferred"
        raise CLIError("未找到指定的 account_id，请先运行 team_accounts.py 查看可用列表")

    active_accounts = [account for account in accounts if account.get("has_active_subscription")]
    if len(active_accounts) == 1:
        return active_accounts[0], "only_active"
    if len(accounts) == 1:
        return accounts[0], "only_account"
    if active_accounts:
        return active_accounts[0], "first_active"
    return accounts[0], "first_account"


def persist_selected_account(
    args: argparse.Namespace,
    selected: dict[str, Any],
) -> None:
    config = dict(args.config_data)
    config["access_token"] = args.at
    config["account_id"] = selected["account_id"]
    config["team_name"] = selected.get("name", "")
    config["subscription_plan"] = selected.get("subscription_plan", "")
    config["base_url"] = args.base_url
    config["proxy"] = args.proxy or ""
    config["max_members"] = config.get("max_members", 6)
    save_config(args.config, config)
    args.config_data = config


class TeamATClient:
    def __init__(self, access_token: str, base_url: str, proxy: Optional[str]) -> None:
        self.access_token = access_token
        self.base_url = base_url.rstrip("/")
        self.proxy = proxy
        self.session: Optional[AsyncSession] = None

    async def __aenter__(self) -> "TeamATClient":
        self.session = AsyncSession(
            impersonate="chrome110",
            proxies={"http": self.proxy, "https": self.proxy} if self.proxy else None,
            timeout=30,
            verify=False,
        )
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self.session:
            await self.session.close()

    async def request(
        self,
        method: str,
        path: str,
        *,
        account_id: Optional[str] = None,
        json_data: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        if not self.session:
            raise CLIError("HTTP session 未初始化")

        url = f"{self.base_url}{path}"
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://chatgpt.com/",
            "Origin": "https://chatgpt.com",
            "Connection": "keep-alive",
        }
        if account_id:
            headers["chatgpt-account-id"] = account_id
        if json_data is not None:
            headers["Content-Type"] = "application/json"

        if method == "GET":
            response = await self.session.get(url, headers=headers)
        elif method == "POST":
            response = await self.session.post(url, headers=headers, json=json_data)
        elif method == "DELETE":
            response = await self.session.delete(url, headers=headers, json=json_data)
        else:
            raise CLIError(f"不支持的方法: {method}")

        try:
            data = response.json()
        except Exception:
            data = None

        if 200 <= response.status_code < 300:
            return data if isinstance(data, dict) else {"raw_text": response.text}

        error_message = response.text
        if isinstance(data, dict):
            detail = data.get("detail") or data.get("error") or data.get("message")
            if detail:
                error_message = str(detail)

        raise CLIError(f"HTTP {response.status_code}: {error_message}")

    async def get_team_accounts(self) -> list[dict[str, Any]]:
        data = await self.request("GET", "/accounts/check/v4-2023-04-27")
        accounts = []
        for account_id, info in data.get("accounts", {}).items():
            account = info.get("account", {})
            entitlement = info.get("entitlement", {})
            if account.get("plan_type") != "team":
                continue
            accounts.append(
                {
                    "account_id": account_id,
                    "name": account.get("name", ""),
                    "plan_type": account.get("plan_type", ""),
                    "account_user_role": account.get("account_user_role", ""),
                    "subscription_plan": entitlement.get("subscription_plan", ""),
                    "expires_at": entitlement.get("expires_at", ""),
                    "has_active_subscription": entitlement.get("has_active_subscription", False),
                }
            )
        return accounts

    async def resolve_team_account(self, account_id: Optional[str]) -> dict[str, Any]:
        accounts = await self.get_team_accounts()
        selected, _ = select_team_account(accounts, account_id)
        return selected

    async def get_joined_members(self, account_id: str) -> list[dict[str, Any]]:
        all_members = []
        offset = 0
        limit = 50

        while True:
            data = await self.request(
                "GET",
                f"/accounts/{account_id}/users?limit={limit}&offset={offset}",
            )
            items = data.get("items", [])
            total = data.get("total", 0)
            for item in items:
                all_members.append(
                    {
                        "user_id": item.get("id"),
                        "email": item.get("email"),
                        "name": item.get("name"),
                        "role": item.get("role"),
                        "added_at": item.get("created_time"),
                        "status": "joined",
                        "raw": item,
                    }
                )
            if len(all_members) >= total:
                break
            offset += limit

        return all_members

    async def get_invites(self, account_id: str) -> list[dict[str, Any]]:
        data = await self.request("GET", f"/accounts/{account_id}/invites", account_id=account_id)
        invites = []
        for item in data.get("items", []):
            invites.append(
                {
                    "user_id": None,
                    "email": item.get("email_address"),
                    "name": None,
                    "role": item.get("role"),
                    "added_at": item.get("created_time"),
                    "status": "invited",
                    "raw": item,
                }
            )
        return invites

    async def get_settings(self, account_id: str) -> dict[str, Any]:
        try:
            return await self.request("GET", f"/accounts/{account_id}/settings", account_id=account_id)
        except CLIError:
            return {}

    async def get_team_info(self, account_id: Optional[str], max_members: int) -> dict[str, Any]:
        account = await self.resolve_team_account(account_id)
        resolved_account_id = account["account_id"]
        joined = await self.get_joined_members(resolved_account_id)
        invites = await self.get_invites(resolved_account_id)
        settings = await self.get_settings(resolved_account_id)
        beta_settings = settings.get("beta_settings", {}) if isinstance(settings, dict) else {}
        occupied_slots = len(joined) + len(invites)

        return {
            "account_id": resolved_account_id,
            "team_name": account.get("name"),
            "plan_type": account.get("plan_type"),
            "subscription_plan": account.get("subscription_plan"),
            "expires_at": account.get("expires_at"),
            "has_active_subscription": account.get("has_active_subscription"),
            "account_user_role": account.get("account_user_role"),
            "current_members": len(joined),
            "pending_invites": len(invites),
            "occupied_slots": occupied_slots,
            "max_members": max_members,
            "device_code_auth_enabled": beta_settings.get("codex_device_code_auth", False),
        }


async def cmd_token_info(args: argparse.Namespace) -> dict[str, Any]:
    token = token_summary(args.at)
    return {
        "成功": True,
        "令牌信息": {
            "邮箱": token.get("email"),
            "用户ID": token.get("user_id"),
            "ChatGPT账户ID": token.get("chatgpt_account_id"),
            "ChatGPT计划类型": token.get("chatgpt_plan_type"),
            "过期时间": token.get("expires_at"),
            "是否已过期": token.get("is_expired"),
        },
    }


async def cmd_accounts(args: argparse.Namespace) -> dict[str, Any]:
    async with TeamATClient(args.at, args.base_url, args.proxy) as client:
        accounts = await client.get_team_accounts()
        return {
            "成功": True,
            "团队账户列表": [输出账户(account) for account in accounts],
            "总数": len(accounts),
        }


async def resolve_and_persist_account(
    client: TeamATClient,
    args: argparse.Namespace,
) -> dict[str, Any]:
    accounts = await client.get_team_accounts()
    selected, selection_mode = select_team_account(accounts, getattr(args, "account_id", None))
    args.account_id = selected["account_id"]
    persist_selected_account(args, selected)
    selected = dict(selected)
    selected["selection_mode"] = selection_mode
    return selected


async def cmd_info(args: argparse.Namespace) -> dict[str, Any]:
    async with TeamATClient(args.at, args.base_url, args.proxy) as client:
        await resolve_and_persist_account(client, args)
        team = await client.get_team_info(args.account_id, args.max_members)
        return {
            "成功": True,
            "团队信息": 输出团队信息(team),
        }


async def cmd_status(args: argparse.Namespace) -> dict[str, Any]:
    async with TeamATClient(args.at, args.base_url, args.proxy) as client:
        await resolve_and_persist_account(client, args)
        team = await client.get_team_info(args.account_id, args.max_members)
        expires_at = parse_iso_datetime(team.get("expires_at"))
        now = datetime.now(timezone.utc)
        if expires_at and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        is_expired = bool(expires_at and expires_at <= now)

        if team["occupied_slots"] >= team["max_members"]:
            status = "full"
        elif is_expired:
            status = "expired"
        else:
            status = "active"

        状态中文 = {
            "active": "可用",
            "full": "已满",
            "expired": "已过期",
        }.get(status, status)

        return {
            "成功": True,
            "团队状态": {
                "账户ID": team["account_id"],
                "团队名称": team["team_name"],
                "订阅计划": team["subscription_plan"],
                "到期时间": team["expires_at"],
                "当前成员数": team["current_members"],
                "待接受邀请数": team["pending_invites"],
                "占用席位数": team["occupied_slots"],
                "最大成员数": team["max_members"],
                "状态": 状态中文,
            },
        }


async def cmd_members(args: argparse.Namespace) -> dict[str, Any]:
    async with TeamATClient(args.at, args.base_url, args.proxy) as client:
        account = await resolve_and_persist_account(client, args)
        account_id = account["account_id"]
        joined = await client.get_joined_members(account_id)
        invites = await client.get_invites(account_id)
        all_members = joined + invites
        return {
            "成功": True,
            "账户ID": account_id,
            "已加入人数": len(joined),
            "待接受邀请人数": len(invites),
            "总人数": len(all_members),
            "成员列表": [输出成员(member) for member in all_members],
        }


async def cmd_add_member(args: argparse.Namespace) -> dict[str, Any]:
    async with TeamATClient(args.at, args.base_url, args.proxy) as client:
        account = await resolve_and_persist_account(client, args)
        data = await client.request(
            "POST",
            f"/accounts/{account['account_id']}/invites",
            account_id=account["account_id"],
            json_data={
                "email_addresses": [args.email],
                "role": "standard-user",
                "resend_emails": True,
            },
        )
        return {
            "成功": True,
            "操作": "邀请成员",
            "账户ID": account["account_id"],
            "邮箱": args.email,
            "结果": data,
        }


async def cmd_delete_member(args: argparse.Namespace) -> dict[str, Any]:
    async with TeamATClient(args.at, args.base_url, args.proxy) as client:
        account = await resolve_and_persist_account(client, args)
        data = await client.request(
            "DELETE",
            f"/accounts/{account['account_id']}/users/{args.user_id}",
            account_id=account["account_id"],
        )
        return {
            "成功": True,
            "操作": "按用户ID踢出成员",
            "账户ID": account["account_id"],
            "用户ID": args.user_id,
            "结果": data,
        }


async def cmd_delete_member_by_email(args: argparse.Namespace) -> dict[str, Any]:
    async with TeamATClient(args.at, args.base_url, args.proxy) as client:
        account = await resolve_and_persist_account(client, args)
        joined_members = await client.get_joined_members(account["account_id"])

        target_email = args.email.strip().lower()
        target_member = next(
            (member for member in joined_members if (member.get("email") or "").strip().lower() == target_email),
            None,
        )

        if not target_member:
            raise CLIError(f"未找到已加入的成员邮箱: {args.email}")

        user_id = target_member.get("user_id")
        if not user_id:
            raise CLIError(f"成员 {args.email} 缺少 user_id，无法执行踢出")

        data = await client.request(
            "DELETE",
            f"/accounts/{account['account_id']}/users/{user_id}",
            account_id=account["account_id"],
        )
        return {
            "成功": True,
            "操作": "按邮箱踢出成员",
            "账户ID": account["account_id"],
            "邮箱": args.email,
            "用户ID": user_id,
            "结果": data,
        }


async def cmd_revoke_invite(args: argparse.Namespace) -> dict[str, Any]:
    async with TeamATClient(args.at, args.base_url, args.proxy) as client:
        account = await resolve_and_persist_account(client, args)
        data = await client.request(
            "DELETE",
            f"/accounts/{account['account_id']}/invites",
            account_id=account["account_id"],
            json_data={"email_address": args.email},
        )
        return {
            "成功": True,
            "操作": "撤回邀请",
            "账户ID": account["account_id"],
            "邮箱": args.email,
            "结果": data,
        }


async def cmd_sync_account(args: argparse.Namespace) -> dict[str, Any]:
    async with TeamATClient(args.at, args.base_url, args.proxy) as client:
        accounts = await client.get_team_accounts()
        selected, selection_mode = select_team_account(accounts, args.account_id)
        persist_selected_account(args, selected)

        选择方式中文 = {
            "preferred": "使用传入的 account_id",
            "only_active": "自动选择唯一有效订阅账户",
            "only_account": "自动选择唯一账户",
            "first_active": "自动选择第一个有效订阅账户",
            "first_account": "自动选择第一个账户",
        }.get(selection_mode, selection_mode)

        return {
            "成功": True,
            "配置文件路径": str(args.config),
            "选择方式": 选择方式中文,
            "已写入账户": 输出账户(selected),
            "全部可用账户": [输出账户(account) for account in accounts],
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="team_at_tool.py",
        description="使用一个 Access Token 直接操作 ChatGPT Team",
    )
    parser.add_argument("--at", dest="at", default=None, help="Access Token，也可使用环境变量 ACCESS_TOKEN")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="后端接口基础地址")
    parser.add_argument("--proxy", default=None, help="可选代理，例如 http://127.0.0.1:7890")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="配置文件路径")

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("token-info", help="解析当前 AT")
    subparsers.add_parser("accounts", help="列出当前 AT 可访问的 Team 账户")

    sync_parser = subparsers.add_parser("sync-account", help="用 AT 获取并写入 account_id 到配置文件")
    sync_parser.add_argument("--account-id", default=None)

    info_parser = subparsers.add_parser("info", help="查询 Team 信息")
    info_parser.add_argument("--account-id", default=None)
    info_parser.add_argument("--max-members", type=int, default=6)

    status_parser = subparsers.add_parser("status", help="查询 Team 状态")
    status_parser.add_argument("--account-id", default=None)
    status_parser.add_argument("--max-members", type=int, default=6)

    members_parser = subparsers.add_parser("members", help="查询 Team 成员和邀请")
    members_parser.add_argument("--account-id", default=None)

    add_parser = subparsers.add_parser("add-member", help="邀请成员加入 Team")
    add_parser.add_argument("--account-id", default=None)
    add_parser.add_argument("--email", required=True)

    delete_parser = subparsers.add_parser("delete-member", help="删除已加入成员")
    delete_parser.add_argument("--account-id", default=None)
    delete_parser.add_argument("--user-id", required=True)

    delete_by_email_parser = subparsers.add_parser("delete-member-by-email", help="按邮箱删除已加入成员")
    delete_by_email_parser.add_argument("--account-id", default=None)
    delete_by_email_parser.add_argument("--email", required=True)

    revoke_parser = subparsers.add_parser("revoke-invite", help="撤回待加入邀请")
    revoke_parser.add_argument("--account-id", default=None)
    revoke_parser.add_argument("--email", required=True)

    return parser


async def run(args: argparse.Namespace) -> dict[str, Any]:
    commands = {
        "token-info": cmd_token_info,
        "accounts": cmd_accounts,
        "sync-account": cmd_sync_account,
        "info": cmd_info,
        "status": cmd_status,
        "members": cmd_members,
        "add-member": cmd_add_member,
        "delete-member": cmd_delete_member,
        "delete-member-by-email": cmd_delete_member_by_email,
        "revoke-invite": cmd_revoke_invite,
    }
    return await commands[args.command](args)


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.config = Path(args.config)
    args.config_data = load_config(args.config)
    args.at = args.at or os.environ.get("ACCESS_TOKEN") or args.config_data.get("access_token")
    if args.base_url == DEFAULT_BASE_URL and args.config_data.get("base_url"):
        args.base_url = args.config_data["base_url"]
    if args.proxy is None and args.config_data.get("proxy"):
        args.proxy = args.config_data["proxy"]
    if hasattr(args, "account_id") and not args.account_id and args.config_data.get("account_id"):
        args.account_id = args.config_data.get("account_id")
    if hasattr(args, "max_members") and getattr(args, "max_members", 6) == 6 and args.config_data.get("max_members"):
        args.max_members = int(args.config_data["max_members"])

    if args.command != "accounts" and args.command != "token-info" and not args.at:
        parser.error("必须提供 --at、环境变量 ACCESS_TOKEN 或在配置文件里填写 access_token")

    if args.command in {"accounts", "token-info", "sync-account"} and not args.at:
        parser.error("必须提供 --at 或环境变量 ACCESS_TOKEN")

    try:
        result = asyncio.run(run(args))
        print_json(result)
        return 0
    except CLIError as exc:
        print_json({"成功": False, "错误": str(exc)})
        return 1
    except KeyboardInterrupt:
        print_json({"成功": False, "错误": "已取消"})
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

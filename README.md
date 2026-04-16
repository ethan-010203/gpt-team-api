# Team AT Python Scripts

这些脚本直接使用 `Access Token (AT)` 请求 ChatGPT Team 后端接口。

## 安装

建议先创建虚拟环境并安装依赖：

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## 配置

仓库不会提交你的本地敏感配置。先复制示例文件：

```bash
cp config.example.json config.json
```

然后编辑 `config.json`，把你的 `access_token` 填进去。

## 快速开始

核心命令：

```bash
.venv/bin/python team_at_tool.py status
```

常用脚本：

```bash
.venv/bin/python team_token_info.py
.venv/bin/python team_accounts.py
.venv/bin/python team_sync_account.py
.venv/bin/python team_info.py
.venv/bin/python team_status.py
.venv/bin/python team_members.py
.venv/bin/python team_invite.py
.venv/bin/python team_kick.py
.venv/bin/python team_revoke_invite.py
```

推荐流程：

1. 复制 `config.example.json` 为 `config.json` 并填写 `access_token`
2. 直接运行你要的脚本，例如：

```bash
.venv/bin/python team_status.py
.venv/bin/python team_members.py
```

这些脚本会：

- 自动读取 `config.json` 里的 `access_token`
- 自动查询可用 Team
- 自动选择一个 `account_id`
- 自动把选中的 `account_id` 写回 `config.json`

如果你想手动指定 `account_id`，仍然可以：

```bash
.venv/bin/python team_status.py a00ac98b-xxxx
```

## 各脚本用法

查看 Token 信息：

```bash
.venv/bin/python team_token_info.py [AT]
```

列出可访问的 Team 账户：

```bash
.venv/bin/python team_accounts.py [AT]
```

同步 account_id 到配置文件：

```bash
.venv/bin/python team_sync_account.py [AT] [account_id]
```

这个脚本是可选的，不再是前置步骤。

查看 Team 基础信息：

```bash
.venv/bin/python team_info.py [account_id] [max_members]
```

查看 Team 状态：

```bash
.venv/bin/python team_status.py [account_id] [max_members]
```

查看 Team 成员和邀请：

```bash
.venv/bin/python team_members.py [account_id]
```

邀请成员：

```bash
.venv/bin/python team_invite.py <email> [account_id]
```

踢出成员：

```bash
.venv/bin/python team_kick.py <user_id> [account_id]
```

撤回邀请：

```bash
.venv/bin/python team_revoke_invite.py <email> [account_id]
```

## 参数说明

- `AT`
  - 主要给 `team_token_info.py`、`team_accounts.py`、`team_sync_account.py` 用
  - 不传时会从 `config.json` 的 `access_token` 读取
- `account_id`
  - Team 对应的 ChatGPT account ID
  - 一般会在你首次运行状态、成员、邀请等脚本时自动写入到 `config.json`
  - 如果想强制指定，也可以手动传参
- `max_members`
  - 默认 `6`
- `user_id`
  - 先用 `team_members.py` 查，再从返回结果中的 `user_id` 取值

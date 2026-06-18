# Green Bubble Chat Assistant

一个面向 macOS 本地“绿泡泡”桌面客户端的 Codex Skill。它帮助用户在自己的电脑上只读查看、摘要和导出本地聊天记录。

项目重点是本地优先、只读访问和最小暴露：

- 只读取本机数据库，不写入聊天客户端数据库。
- key 只保存到本地受限权限文件，不要求用户贴到对话里。
- 首次配置脚本会生成 `$HOME/Documents/wechat_keys.txt`，随后导入到 `$HOME/.codex/secrets/wechat-chat-assistant/config.json`。
- 导出的聊天记录默认保存在 `$HOME/Documents/wechat_chat_exports/`，不应提交到 GitHub。

## Support Matrix

| 环境 | 状态 | 说明 |
| --- | --- | --- |
| macOS Apple Silicon + 4.x 桌面客户端 | 支持 | 当前正式支持的路径。key 提取脚本使用 LLDB 捕获登录过程中的 SQLCipher 派生 key。 |
| macOS Intel | 不作为正式支持 | 读取逻辑可能相似，但随包提取脚本会提前退出，避免在未验证环境里继续操作。 |
| Windows WeChat 4.x | 暂不支持 | WeChat 4.x 的主进程/模块布局和 macOS 不同，不能运行本项目的 macOS 脚本。 |
| Linux / WSL / Docker | 不支持 | 本项目读取的是 macOS 桌面客户端本地容器数据。 |

## Windows 4.x Known Difference

群友反馈里提到的 Windows 路线和本项目当前 macOS 路线不是同一个实现。

Windows WeChat 4.x 可能不再有旧脚本常找的 `WeChatWin.dll`，主 DLL 可能是 `Weixin.dll`，进程也可能是 `Weixin.exe`。因此，任何依赖 `WeChatWin.dll` 的 Windows 取 key 脚本都需要先诊断 `Weixin.exe` 的内存模块布局，再按 `Weixin.dll` 和 SQLCipher 4 参数重新验证。

本仓库目前不会把这条 Windows 路线伪装成已支持功能。遇到 `Weixin.exe`、`Weixin.dll`、`WeChatWin.dll` 相关问题时，请不要运行 `wechat_key_extractor.sh`；它只面向 macOS Apple Silicon。

## Install From GitHub Release

下载最新 Release 附件：

```bash
curl -L -o green-bubble-chat-assistant.zip \
  https://github.com/Ronnie2025/green-bubble-chat-assistant/releases/latest/download/green-bubble-chat-assistant.zip
unzip green-bubble-chat-assistant.zip
cd wechat-chat-assistant-package
```

也可以直接 clone 仓库：

```bash
git clone https://github.com/Ronnie2025/green-bubble-chat-assistant.git
cd green-bubble-chat-assistant
```

## Install Skill

依赖：

```bash
xcode-select --install
brew install sqlcipher
```

把 skill 目录复制到 Codex skills 目录：

```bash
mkdir -p "$HOME/.codex/skills"
cp -R wechat-chat-assistant "$HOME/.codex/skills/wechat-chat-assistant"
```

然后重启 Codex，让新 skill 生效。

## First Run On macOS Apple Silicon

先检查环境：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" doctor
```

如果本机还没有 key 文件，需要按教程临时关闭 SIP，重启回正常 macOS 后运行：

```bash
bash "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_key_extractor.sh"
```

脚本会先确认当前系统是 macOS Apple Silicon，并检查 `lldb`、`sqlcipher` 和 SIP 状态。如果不是支持环境，它会在附加进程前退出并说明原因。

脚本会引导你重新登录桌面客户端。注意：SIP 前只需要确认账号能正常登录；真正提取时需要在 LLDB 附加后重新登录，因为 key 通常在登录过程中派生。已经在线的会话通常捕获不到 key。

匹配结果会写入：

```text
$HOME/Documents/wechat_keys.txt
```

导入 key：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" init
```

验证：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" doctor
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" sessions --limit 5
```

确认可以只读列出会话后，再回到恢复模式重新开启 SIP。

## Daily Use

多数情况下不需要每天重新取 key。只要数据库 key 没变，日常读取和导出直接运行 `sessions`、`read` 或 `export` 即可。

需要重新取 key 的常见情况：

- 桌面客户端升级后数据库打不开。
- 切换账号或新增账号。
- `$HOME/.codex/secrets/wechat-chat-assistant/config.json` 被删除。
- `doctor` 显示 key 缺失或读取失败。

## Usage

列最近会话：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" sessions --limit 30
```

读取最近消息：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" read --user "联系人或群名" --limit 50 --oldest-first
```

导出会话：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" export --user "联系人或群名" --limit 10000
```

## Safety Notes

- 只用于读取你自己设备、自己账号下的本地数据。
- 不要提交 `wechat_keys.txt`、`config.json`、聊天导出、数据库文件或终端输出。
- 首次 key 提取需要临时关闭 SIP；导入并验证可以读取后应重新开启 SIP。
- Skill 默认关闭隐式调用，需要用户明确要求读取或导出。
- `doctor` 默认会脱敏本机路径；排查多账号时可加 `--show-paths` 显示完整本地路径。
- 公开介绍使用“绿泡泡”称呼，脚本内部仍会使用客户端真实进程名和系统路径来完成本地匹配。

## Troubleshooting

- `sqlcipher not found`：运行 `brew install sqlcipher`。
- `lldb not found`：运行 `xcode-select --install`。
- `Unsupported platform`：确认是在 macOS Apple Silicon 上运行；Windows/Intel/Linux 不要运行随包 key 提取脚本。
- SIP 未关闭：进入恢复模式执行 `csrutil disable`，重启回正常系统后再提取 key。
- 没有捕获到 key：确认客户端是在 LLDB 附加后重新登录的，不是原本已在线状态。
- 找不到 `db_storage`：确认桌面客户端已安装并完成过登录。
- 多账号：先运行 `doctor` 查看候选账号数量；必要时用 `--show-paths` 查看完整路径，再用 `--account-dir` 指定。
- 客户端升级后打不开数据库：重新提取 key，再运行 `init --force`。
- 导入后可删除 `$HOME/Documents/wechat_keys.txt`，保留的安全配置位于 `$HOME/.codex/secrets/wechat-chat-assistant/config.json`。
- Windows WeChat 4.x 相关报错：如果报错提到找不到 `WeChatWin.dll`，先确认实际主模块是否为 `Weixin.dll`；本项目不提供 Windows 正式取 key 支持。

## Limitations

- 主要面向 macOS Apple Silicon 和 4.x 桌面客户端。
- 文本消息可直接读取；图片、语音、转账、红包、附件等非文本内容暂不解析。
- 不保证所有客户端版本或数据库结构都兼容。
- Windows 4.x 的 `Weixin.exe` / `Weixin.dll` 路线未在本仓库实现。

## Project Layout

```text
wechat-chat-assistant/
├── SKILL.md
├── agents/openai.yaml
├── references/
└── scripts/
    ├── wechat_chat_assistant.py
    └── wechat_key_extractor.sh
```

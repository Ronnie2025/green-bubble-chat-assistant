# Green Bubble Chat Assistant

一个面向 macOS 本地“绿泡泡”桌面客户端的 Codex Skill。它帮助用户在自己的电脑上只读查看、摘要和导出本地聊天记录。

项目重点是本地优先和最小暴露：

- 只读取本机数据库，不写入聊天客户端数据库。
- key 只保存到本地受限权限文件，不要求用户贴到对话里。
- 首次配置脚本会生成 `$HOME/Documents/wechat_keys.txt`，随后导入到 `$HOME/.codex/secrets/wechat-chat-assistant/config.json`。
- 导出的聊天记录默认保存在 `$HOME/Documents/wechat_chat_exports/`，不应提交到 GitHub。

## Install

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

## First Run

先检查环境：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" doctor
```

如果本机还没有 key 文件，需要按教程关闭 SIP，重启回正常 macOS 后运行：

```bash
bash "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_key_extractor.sh"
```

脚本会引导你重新登录桌面客户端。注意：SIP 前只需要确认账号能正常登录；真正提取时需要在 LLDB 附加后重新登录，因为 key 通常在登录过程中派生。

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
- 首次 key 提取需要临时关闭 SIP；导入并验证完成后应重新开启 SIP。
- Skill 默认关闭隐式调用，需要用户明确要求读取或导出。
- `doctor` 默认会脱敏本机路径；排查多账号时可加 `--show-paths` 显示完整本地路径。
- 公开介绍使用“绿泡泡”称呼，脚本内部仍会使用客户端真实进程名和系统路径来完成本地匹配。

## Troubleshooting

- `sqlcipher not found`：运行 `brew install sqlcipher`。
- `lldb not found`：运行 `xcode-select --install`。
- SIP 未关闭：进入恢复模式执行 `csrutil disable`，重启回正常系统后再提取 key。
- 没有捕获到 key：确认客户端是在 LLDB 附加后重新登录的，不是原本已在线状态。
- 找不到 `db_storage`：确认桌面客户端已安装并完成过登录。
- 多账号：先运行 `doctor` 查看候选账号数量；必要时用 `--show-paths` 查看完整路径，再用 `--account-dir` 指定。
- 客户端升级后打不开数据库：重新提取 key，再运行 `init --force`。
- 导入后可删除 `$HOME/Documents/wechat_keys.txt`，保留的安全配置位于 `$HOME/.codex/secrets/wechat-chat-assistant/config.json`。

## Limitations

- 主要面向 macOS Apple Silicon 和 4.x 桌面客户端。
- 文本消息可直接读取；图片、语音、转账、红包、附件等非文本内容暂不解析。
- 不保证所有客户端版本或数据库结构都兼容。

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

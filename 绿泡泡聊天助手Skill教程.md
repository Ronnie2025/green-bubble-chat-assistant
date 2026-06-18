# 绿泡泡聊天助手 Skill 教程

这份教程配合 `wechat-chat-assistant` Skill 使用。把 Skill 文件夹安装到对方的 Codex skill 目录后，就可以让 Codex 读取本机绿泡泡聊天记录。

## 安装

默认安装路径：

```text
$HOME/.codex/skills/wechat-chat-assistant
```

如果拿到的是压缩包，解压后保证目录结构类似：

```text
$HOME/.codex/skills/wechat-chat-assistant/
├── SKILL.md
├── agents/openai.yaml
├── references/
└── scripts/
    ├── wechat_chat_assistant.py
    └── wechat_key_extractor.sh
```

核心脚本：

```text
$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py
```

敏感配置会保存在：

```text
$HOME/.codex/secrets/wechat-chat-assistant/config.json
```

导出目录：

```text
$HOME/Documents/wechat_chat_exports
```

## 支持范围

当前正式支持 macOS Apple Silicon + 4.x 桌面客户端。

Windows 4.x 路线暂不支持。群友反馈里的 `Weixin.exe` / `Weixin.dll` 和旧脚本常找的 `WeChatWin.dll` 是 Windows 模块布局问题，不要用随包的 macOS `wechat_key_extractor.sh` 去处理。Windows 需要先单独诊断 `Weixin.exe` 的内存模块，再验证 `Weixin.dll` 和 SQLCipher 4 参数。

## 日常用法

安装后，可以直接对 Codex 说：

```text
帮我读取某某的聊天记录
```

或者：

```text
帮我导出和某某的完整聊天记录
```

Codex 会使用 `$wechat-chat-assistant`，先定位联系人或群，再读取或导出。

## 第一次使用

第一次需要有本地解密出来的 key 文件。默认路径是：

```text
$HOME/Documents/wechat_keys.txt
```

如果还没有 key 文件，先做 macOS SIP 前置步骤。以下按 Apple Silicon / M 系列 Mac 操作：

1. 先保持绿泡泡已登录，然后正常关机。
2. 长按电源键，不要松开，直到看到“正在载入启动选项”。
3. 出现启动磁盘和“选项”后，点“选项” → “继续”。
4. 进入恢复模式后，选择你的用户账号并输入 Mac 登录密码。
5. 顶部菜单栏点：实用工具 → 终端。
6. 在终端输入：

```bash
csrutil disable
```

7. 按回车后，如果提示确认，输入 `y` 或按提示确认。
8. 重启 Mac。
9. 回到正常系统后，打开终端验证：

```bash
csrutil status
```

看到类似下面这行，就说明关闭成功：

```text
System Integrity Protection status: disabled.
```

如果恢复模式终端提示 `System Integrity Protection is off`，并提示重启后生效，这也是正确状态。此时不要执行 `csrutil enable`，先重启回正常系统继续取 key。

关闭后回来告诉 Codex：

```text
已关闭 SIP
```

然后让 Codex 运行随包脚本获取 Green Bubble decrypt key：

```bash
bash "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_key_extractor.sh"
```

这个脚本会重新启动绿泡泡、附加 LLDB、让你重新扫码或输入密码登录，然后把匹配结果写到本地：

```text
$HOME/Documents/wechat_keys.txt
```

脚本不会把 key 值打印到对话里，也不会要求你把 key 粘贴到对话里。

导入命令：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" init
```

导入后，key 会保存到 `$HOME/.codex/secrets/wechat-chat-assistant/config.json`，权限是 `600`，不会在对话里输出 key。

导入完成、确认可以读取聊天后，再按同样方式进入恢复模式执行：

```bash
csrutil enable
```

回到系统后验证：

```bash
csrutil status
```

看到下面状态表示 SIP 已重新打开：

```text
System Integrity Protection status: enabled.
```

## 手动命令

检查环境：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" doctor
```

列最近会话：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" sessions --limit 30
```

读取最近 50 条：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" read --user 某某 --limit 50 --oldest-first
```

导出完整会话：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" export --user 某某 --limit 10000
```

输出 JSON：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" --json read --user 某某 --limit 50
```

## 注意事项

- 读取是只读模式，不会改绿泡泡数据库。
- 文本消息可以直接读取；图片、语音、转账、红包、附件等暂时显示为 `[non-text message: local_type=...]`。
- 如果匹配到多个联系人，先用 `sessions --limit 100` 找到准确的 `username`，再读取。
- 如果绿泡泡数据库更新后打不开，重新生成 `wechat_keys.txt`，再运行 `init --force`。
- 不要把 key 贴到对话里；让 Codex 写本地文件并导入。

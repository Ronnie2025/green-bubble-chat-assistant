# 发给对方 Codex 的提示

请把我发给你的 `wechat-chat-assistant` Skill 安装到本机：

```text
$HOME/.codex/skills/wechat-chat-assistant
```

然后阅读随包的《绿泡泡聊天助手Skill教程.md》，帮我完成本机绿泡泡聊天记录读取能力。

目标效果：

```text
帮我读取某某的聊天记录
帮我导出和某某的完整聊天记录
帮我看看最近绿泡泡会话列表
```

第一次使用时，如果本机还没有 `$HOME/Documents/wechat_keys.txt`，请先确认我是 Apple Silicon / M 系列 Mac，并引导我按教程关闭 SIP。关闭后我会回来告诉你：

```text
已关闭 SIP
```

如果我是 Windows，或者截图/报错里出现 `Weixin.exe`、`Weixin.dll`、`WeChatWin.dll`，不要运行随包的 macOS key 提取脚本。请先说明：本包当前正式支持 macOS Apple Silicon；Windows WeChat 4.x 可能使用 `Weixin.dll` 而不是旧的 `WeChatWin.dll`，需要单独诊断 Windows 进程模块布局。

如果我发来 `csrutil disable` 成功的截图，或者截图里写着 `System Integrity Protection is off`，请判断为取 key 前置步骤已成功。此时让我重启回正常系统继续取 key，不要让我执行 `csrutil enable`。

然后你继续运行随包脚本获取 Green Bubble decrypt key：

```bash
bash "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_key_extractor.sh"
```

脚本会写入本地：

```text
$HOME/Documents/wechat_keys.txt
```

再运行：

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" init
```

key 导入成功并验证可以读取聊天后，才提醒我重新进入恢复模式执行：

```bash
csrutil enable
```

最后用下面命令确认 SIP 已恢复：

```bash
csrutil status
```

要求：

- 不要让我把 key 粘贴到对话里。
- 不要把 key 打印出来。
- 获取 key 时优先使用随包的 `scripts/wechat_key_extractor.sh`。
- 只在 macOS Apple Silicon 上运行随包 key 提取脚本；Windows 先说明不支持边界。
- 不要写入绿泡泡数据库，只读读取。
- 如果匹配到多个联系人，先列会话让我确认准确对象。

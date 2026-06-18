# macOS SIP And First-Run Key Setup

Use this only when secure config is missing and no local `wechat_keys.txt` is available.

This document is only for macOS Apple Silicon. It does not apply to Windows WeChat.

If a user mentions `Weixin.exe`, `Weixin.dll`, or `WeChatWin.dll`, stop this workflow and explain that Windows WeChat 4.x may use `Weixin.dll` instead of the older `WeChatWin.dll`. A Windows key extractor needs a separate process/module diagnosis and is not bundled here.

## Gate

Confirm these points before asking the user to reboot:

- The Mac is Apple Silicon / M-series.
- WeChat is installed and the target account is already logged in.
- The user understands SIP should be re-enabled after key extraction.
- The user will not paste DB keys into chat; the key file should be written locally.

## Disable SIP On Apple Silicon

Ask the user to do this manually:

1. Keep WeChat logged in, then shut down the Mac normally.
2. Press and hold the power button until "正在载入启动选项" appears.
3. When the startup disk and "选项" appear, choose "选项" -> "继续".
4. In recovery mode, select the user account and enter the Mac login password.
5. From the top menu bar, open "实用工具" -> "终端".
6. Run:

```bash
csrutil disable
```

7. If prompted, confirm with `y` or follow the on-screen instruction.
8. Restart the Mac.
9. Back in the normal system, verify:

```bash
csrutil status
```

Expected successful state:

```text
System Integrity Protection status: disabled.
```

If the user shares a recovery-terminal screenshot showing `csrutil disable` succeeded and says the machine must restart for changes to take effect, this is the correct state for the key-extraction stage. Ask them to restart into normal macOS, then verify `csrutil status`. Do not ask them to run `csrutil enable` at this point.

Ask the user to return and say:

```text
已关闭 SIP
```

## After SIP Is Disabled

Run the bundled extractor from normal macOS after SIP is disabled:

```bash
bash "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_key_extractor.sh"
```

The extractor closes and reopens WeChat, attaches LLDB, asks the user to log in, captures candidate keys into a temporary local file, matches them against the WeChat SQLCipher databases, and writes the result to:

```text
$HOME/Documents/wechat_keys.txt
```

The extractor must not print key values. It reports only captured counts, matched database names, and the local output path.

The expected key file format is:

```text
session.db = x'...'
contact.db = x'...'
message_0.db = x'...'
message_1.db = x'...'
```

Then run:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" init
```

If replacing old keys, run:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" init --force
```

## Re-Enable SIP

Only after keys are imported and chat reading is verified, tell the user to re-enter recovery mode with the same Apple Silicon startup flow and run:

```bash
csrutil enable
```

Restart, then verify:

```bash
csrutil status
```

Expected state:

```text
System Integrity Protection status: enabled.
```

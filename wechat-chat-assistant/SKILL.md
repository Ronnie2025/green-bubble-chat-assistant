---
name: wechat-chat-assistant
description: Read, list, summarize, and export local macOS WeChat chat history from the user's own SQLCipher databases. Use when the user asks to read WeChat messages, retrieve chat history with a named person or group such as "帮我读取xx的聊天记录", export a WeChat conversation, inspect recent WeChat sessions, or set up first-run WeChat DB key import for later direct reading.
---

# WeChat Chat Assistant

Use the bundled script for all WeChat chat access. Prefer resolving the skill directory from the loaded `SKILL.md`; if installed in the default location, use:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py"
```

Do not query the encrypted DBs by hand unless the script fails and the failure requires investigation.

## Platform Boundary

This skill's supported implementation is macOS Apple Silicon WeChat 4.x.

If the user is on Windows, mentions `Weixin.exe`, `Weixin.dll`, or `WeChatWin.dll`, or shares an error about a missing Windows module, do not run the macOS extractor. Explain this boundary first:

- Windows WeChat 4.x may use `Weixin.dll` instead of the old `WeChatWin.dll`.
- A Windows extractor must first diagnose the `Weixin.exe` module layout and then verify SQLCipher 4 behavior against that process.
- This bundled `scripts/wechat_key_extractor.sh` is macOS-only and must not be used for Windows.

If the user asks for Windows support, treat it as a separate implementation task, not as a normal first-run setup for this skill.

## Workflow

1. Run `doctor` when first using the skill in a thread, after key changes, or when a read fails:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" doctor
```

2. If secure config is missing, initialize once:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" init
```

This imports `$HOME/Documents/wechat_keys.txt` by default into:

```text
$HOME/.codex/secrets/wechat-chat-assistant/config.json
```

The script sets the secret directory to `700` and the config file to `600`. Never print, paste, summarize, or expose key values in chat.

If the key file is missing, read `references/mac-sip-key-setup.md` and guide the user through the SIP-off first-run key extraction gate. Do not ask the user to paste DB keys into the conversation. After SIP is disabled and the user has restarted into normal macOS, run the bundled extractor:

```bash
bash "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_key_extractor.sh"
```

It writes `$HOME/Documents/wechat_keys.txt` locally, then `init` imports that file. The extractor performs its own platform checks and exits before attaching LLDB if it is not running on macOS Apple Silicon.

Important SIP state rule:

- If the user shows `csrutil disable` succeeded or `csrutil status` says `disabled`, do not tell them to enable SIP yet. Tell them to reboot into the normal macOS session, verify SIP is disabled, and continue extracting the WeChat decrypt keys into `$HOME/Documents/wechat_keys.txt`.
- Only tell the user to run `csrutil enable` after keys have been imported with `init` and a read-only chat access check has passed.

3. For a request like "读取某某的聊天记录", read a small recent window first:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" read --user 某某 --limit 50 --oldest-first
```

If the user asks for full history, export instead of dumping everything into chat:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" export --user 某某 --limit 10000
```

4. If matching is ambiguous, list sessions and rerun with the exact `username`:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" sessions --limit 50
```

5. Summarize the result unless the user explicitly asks for raw transcript. Include the export path when a file is written.

## Commands

- `doctor`: check `sqlcipher`, secret config, account directory, and detected accounts.
- `init`: import DB keys into the local restricted config. Use `--force` after key refresh.
- `scripts/wechat_key_extractor.sh`: first-run Apple Silicon extractor. Requires SIP disabled and a fresh WeChat login. Writes `$HOME/Documents/wechat_keys.txt` without printing key values.
- `sessions --limit N`: list recent visible sessions.
- `read --user QUERY --limit N --oldest-first`: print recent messages for one contact/group.
- `export --user QUERY --limit N`: write one conversation to `$HOME/Documents/wechat_chat_exports/`.
- Add global `--json` before the command when structured output is needed.

## Operating Rules

- Treat WeChat keys and raw chats as private local data. Keep output minimal and task-relevant.
- Do not expose phone numbers, account keys, or sensitive message content unless the user specifically asks for that exact raw content.
- Use the script's read-only SQLCipher mode; never write to WeChat DB files.
- The script reads `message_0.db` and `message_1.db`, merges both when a session exists in both, and orders by `sort_seq/create_time`.
- Non-text messages currently appear as `[non-text message: local_type=...]`; text, links, and visible message content are read directly.
- If a session is not found, run `sessions --limit 100` and search display names, remarks, groups, and usernames.
- If first-run key extraction requires disabling SIP, keep SIP disabled during key extraction. Ensure the user re-enables SIP only after key import and chat-reading verification succeed.
- If the host or screenshot indicates Windows, stop before extraction and explain the `Weixin.dll` versus `WeChatWin.dll` known difference.

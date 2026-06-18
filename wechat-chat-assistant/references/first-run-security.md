# First Run And Security

The skill stores imported WeChat DB keys in:

```text
$HOME/.codex/secrets/wechat-chat-assistant/config.json
```

Expected permissions:

```text
~/.codex/secrets/wechat-chat-assistant  700
config.json                            600
```

Use:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" doctor
```

If config is missing but `$HOME/Documents/wechat_keys.txt` exists, run:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" init
```

If the WeChat DB keys change or a DB fails to open after WeChat updates, regenerate the local key file and run:

```bash
python3 "$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py" init --force
```

Do not print or paste DB keys. Report only whether required keys are present.

If config is missing and the key file does not exist, read `mac-sip-key-setup.md` and guide the user through first-run key extraction with `scripts/wechat_key_extractor.sh`. Keep SIP disabled during extraction. Ensure SIP is re-enabled only after the keys are imported and chat reading is verified.

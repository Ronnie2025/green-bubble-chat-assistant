#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_KEYS_FILE = Path.home() / "Documents" / "wechat_keys.txt"
DEFAULT_SECRET_DIR = Path.home() / ".codex" / "secrets" / "wechat-chat-assistant"
DEFAULT_CONFIG_FILE = DEFAULT_SECRET_DIR / "config.json"
DEFAULT_EXPORT_DIR = Path.home() / "Documents" / "wechat_chat_exports"
DEFAULT_XWECHAT_ROOT = (
    Path.home()
    / "Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files"
)
REQUIRED_DBS = ("session.db", "contact.db", "message_0.db", "message_1.db")

SQLCIPHER_PRAGMAS = """\
PRAGMA key="{key}";
PRAGMA cipher_page_size=4096;
PRAGMA kdf_iter=256000;
PRAGMA cipher_hmac_algorithm=HMAC_SHA512;
PRAGMA cipher_kdf_algorithm=PBKDF2_HMAC_SHA512;
"""


def host_platform() -> tuple[str, str]:
    return platform.system() or sys.platform, platform.machine() or "unknown"


def platform_support_message() -> tuple[str, str]:
    system, machine = host_platform()
    if system != "Darwin":
        return (
            f"{system}/{machine}",
            "unsupported: this skill reads macOS WeChat 4.x local container databases only. "
            "Windows WeChat 4.x may use Weixin.exe/Weixin.dll; do not run the macOS extractor for that route.",
        )
    if machine != "arm64":
        return (
            f"{system}/{machine}",
            "unsupported for bundled key extraction: Apple Silicon arm64 is required. "
            "Existing keys may still be imported only if the macOS database layout is compatible.",
        )
    return f"{system}/{machine}", "supported: macOS Apple Silicon"


def key_setup_hint(script_path: Path) -> str:
    return (
        "Next step on supported macOS Apple Silicon:\n"
        f"  bash \"{script_path.with_name('wechat_key_extractor.sh')}\"\n"
        "Then import the generated key file with:\n"
        f"  python3 \"{script_path}\" init"
    )


@dataclass(frozen=True)
class Database:
    logical_name: str
    path: Path
    key: str


def parse_keys(path: Path) -> dict[str, str]:
    keys: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or " = " not in line:
            continue
        name, key = line.split(" = ", 1)
        keys[name.strip()] = key.strip()
    return keys


def detect_account_dirs(root: Path = DEFAULT_XWECHAT_ROOT) -> list[Path]:
    if not root.exists():
        return []
    candidates: list[Path] = []
    for db_storage in root.glob("*/db_storage"):
        if (
            (db_storage / "session/session.db").exists()
            and (db_storage / "contact/contact.db").exists()
            and (db_storage / "message/message_0.db").exists()
        ):
            candidates.append(db_storage)
    return sorted(candidates)


def display_path(path: Path, show_paths: bool = False) -> str:
    text = str(path.expanduser())
    if show_paths:
        return text
    home = str(Path.home())
    if text == home:
        text = "$HOME"
    elif text.startswith(home + "/"):
        text = "$HOME" + text[len(home):]
    return re.sub(r"(xwechat_files/)[^/]+(/db_storage)", r"\1<account>\2", text)


def secure_write_config(config_path: Path, account_dir: Path, keys: dict[str, str]) -> None:
    missing = [name for name in REQUIRED_DBS if name not in keys]
    if missing:
        raise SystemExit(f"Key file is missing required DB keys: {', '.join(missing)}")
    stored_keys = {name: keys[name] for name in REQUIRED_DBS}

    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.parent.chmod(0o700)
    payload = {
        "version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "account_dir": str(account_dir),
        "keys": stored_keys,
    }
    tmp_path = config_path.with_suffix(config_path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.chmod(0o600)
    tmp_path.replace(config_path)
    config_path.chmod(0o600)


def load_config(config_path: Path) -> dict:
    if not config_path.exists():
        raise FileNotFoundError(config_path)
    data = json.loads(config_path.read_text(encoding="utf-8"))
    if "account_dir" not in data or "keys" not in data:
        raise SystemExit(f"Invalid config file: {config_path}")
    return data


def choose_account_dir(explicit: Path | None, show_paths: bool = False) -> Path:
    if explicit:
        return explicit.expanduser()
    candidates = detect_account_dirs()
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        platform_text, support_text = platform_support_message()
        raise SystemExit(
            "No WeChat db_storage directory found.\n"
            f"Host: {platform_text}\n"
            f"Support: {support_text}\n"
            f"Expected macOS container root: {display_path(DEFAULT_XWECHAT_ROOT, show_paths)}\n"
            "If this is a compatible macOS account, log in to the desktop client once and rerun doctor.\n"
            "If the account directory is elsewhere, pass --account-dir explicitly."
        )
    print("Multiple WeChat accounts found. Pass --account-dir with one of these:", file=sys.stderr)
    for candidate in candidates:
        print(f"  {display_path(candidate, show_paths)}", file=sys.stderr)
    if not show_paths:
        print("Rerun with --show-paths to reveal full local paths.", file=sys.stderr)
    raise SystemExit(2)


def load_or_init_config(args: argparse.Namespace) -> dict:
    config_path = args.config.expanduser()
    if config_path.exists():
        return load_config(config_path)

    keys_file = args.keys_file.expanduser()
    if keys_file.exists():
        account_dir = choose_account_dir(args.account_dir, args.show_paths)
        keys = parse_keys(keys_file)
        secure_write_config(config_path, account_dir, keys)
        print(f"Initialized secure WeChat config: {display_path(config_path, args.show_paths)}", file=sys.stderr)
        return load_config(config_path)

    raise SystemExit(
        "WeChat keys are not initialized. Run:\n"
        f"  {Path(__file__).name} init --keys-file /path/to/wechat_keys.txt\n"
        "The key file is imported into a chmod 600 local config and keys are never printed.\n\n"
        + key_setup_hint(Path(__file__).resolve())
    )


def db_path(account_dir: Path, logical_name: str) -> Path:
    groups = {
        "message_0.db": "message",
        "message_1.db": "message",
        "session.db": "session",
        "contact.db": "contact",
    }
    group = groups[logical_name]
    return account_dir / group / logical_name


def load_db(account_dir: Path, keys: dict[str, str], logical_name: str) -> Database:
    if logical_name not in keys:
        raise SystemExit(f"Missing key for {logical_name} in key file")
    path = db_path(account_dir, logical_name)
    if not path.exists():
        raise SystemExit(f"Database not found: {path}")
    return Database(logical_name=logical_name, path=path, key=keys[logical_name])


def run_sql(db: Database, sql: str) -> list[dict]:
    sqlcipher = shutil.which("sqlcipher")
    if not sqlcipher:
        raise SystemExit("sqlcipher not found. Install it first: brew install sqlcipher")

    script = (
        SQLCIPHER_PRAGMAS.format(key=db.key)
        + ".headers on\n"
        + ".mode json\n"
        + sql.strip()
        + "\n"
    )
    result = subprocess.run(
        [sqlcipher, "-readonly", str(db.path)],
        input=script,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"sqlcipher failed for {db.logical_name}: {detail}")

    stdout = result.stdout.strip()
    if not stdout:
        return []

    # SQLCipher prints a leading "ok" after PRAGMA key. Keep only JSON output.
    start = stdout.find("[")
    if start < 0:
        return []
    payload = stdout[start:]
    try:
        return json.loads(payload)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Cannot parse sqlcipher JSON output from {db.logical_name}") from exc


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def msg_table_name(username: str) -> str:
    return "Msg_" + hashlib.md5(username.encode("utf-8")).hexdigest()


def normalize_text(value: object, keep_newlines: bool = False) -> str:
    if value is None:
        return ""
    text = str(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not keep_newlines:
        text = re.sub(r"\s+", " ", text).strip()
    return text.strip()


def is_readable_text(text: str) -> bool:
    if not text:
        return False
    bad = sum(1 for ch in text if ord(ch) < 32 and ch not in "\n\t")
    return bad <= max(2, len(text) // 20)


def format_time(ts: object) -> str:
    try:
        value = int(ts)
    except (TypeError, ValueError):
        return ""
    if value <= 0:
        return ""
    return datetime.fromtimestamp(value).strftime("%Y-%m-%d %H:%M:%S")


def load_contacts(contact_db: Database) -> dict[str, dict[str, str]]:
    rows = run_sql(
        contact_db,
        """
        SELECT username, nick_name, remark
        FROM contact
        """,
    )
    contacts: dict[str, dict[str, str]] = {}
    for row in rows:
        username = normalize_text(row.get("username"))
        if not username:
            continue
        nick = normalize_text(row.get("nick_name"))
        remark = normalize_text(row.get("remark"))
        display = remark or nick or username
        contacts[username] = {"display": display, "nick_name": nick, "remark": remark}
    return contacts


def load_sessions(session_db: Database) -> list[dict]:
    return run_sql(
        session_db,
        """
        SELECT username, summary, last_timestamp, sort_timestamp, last_msg_type,
               last_msg_sub_type, last_msg_sender, last_sender_display_name, unread_count
        FROM SessionTable
        WHERE is_hidden = 0
        ORDER BY sort_timestamp DESC
        """,
    )


def list_msg_tables(message_dbs: list[Database]) -> dict[str, list[str]]:
    table_map: dict[str, list[str]] = {}
    for db in message_dbs:
        rows = run_sql(
            db,
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table' AND name LIKE 'Msg_%'
            """,
        )
        for row in rows:
            name = normalize_text(row.get("name"))
            if name:
                table_map.setdefault(name, []).append(db.logical_name)
    return table_map


def resolve_display(username: str, contacts: dict[str, dict[str, str]]) -> str:
    if username.endswith("@chatroom"):
        return contacts.get(username, {}).get("display") or username
    return contacts.get(username, {}).get("display") or username


def build_session_rows(
    sessions: list[dict],
    contacts: dict[str, dict[str, str]],
    table_map: dict[str, list[str]],
    include_empty: bool,
) -> list[dict]:
    rows: list[dict] = []
    for session in sessions:
        username = normalize_text(session.get("username"))
        if not username:
            continue
        table = msg_table_name(username)
        message_dbs = table_map.get(table, [])
        if not include_empty and not message_dbs:
            continue
        rows.append(
            {
                "time": format_time(session.get("sort_timestamp") or session.get("last_timestamp")),
                "display": resolve_display(username, contacts),
                "username": username,
                "message_db": ",".join(message_dbs),
                "summary": normalize_text(session.get("summary")),
                "unread": session.get("unread_count", 0),
            }
        )
    return rows


def find_session(
    query: str,
    session_rows: list[dict],
) -> dict:
    exact = [row for row in session_rows if row["username"] == query]
    if len(exact) == 1:
        return exact[0]

    query_lower = query.lower()
    matches = [
        row
        for row in session_rows
        if query_lower in row["username"].lower() or query_lower in row["display"].lower()
    ]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SystemExit(f"No session matched: {query}")

    print("Multiple sessions matched. Use the username column with --user:\n", file=sys.stderr)
    print_table(matches[:20], ["time", "display", "username", "message_db", "summary"], file=sys.stderr)
    raise SystemExit(2)


def extract_group_sender(username: str, content: str) -> tuple[str, str]:
    if not username.endswith("@chatroom"):
        return "", content
    prefix, sep, rest = content.partition(":\n")
    if sep and prefix:
        return prefix, rest
    return "", content


def decode_message(row: dict, session_username: str, contacts: dict[str, dict[str, str]]) -> dict:
    content = normalize_text(row.get("message_content"), keep_newlines=True)
    compressed = normalize_text(row.get("compress_content"), keep_newlines=True)
    text = content if is_readable_text(content) else compressed
    if not is_readable_text(text):
        text = f"[non-text message: local_type={row.get('local_type')}]"

    sender_username, text = extract_group_sender(session_username, text)
    sender = resolve_display(sender_username, contacts) if sender_username else ""

    return {
        "time": format_time(row.get("create_time")),
        "local_id": row.get("local_id"),
        "local_type": row.get("local_type"),
        "sender": sender,
        "sender_username": sender_username,
        "text": normalize_text(text, keep_newlines=True),
    }


def print_table(rows: list[dict], columns: list[str], file=sys.stdout) -> None:
    if not rows:
        print("(no rows)", file=file)
        return
    widths = {
        col: min(
            max(len(col), *(len(normalize_text(row.get(col))) for row in rows)),
            48 if col in {"display", "summary", "text"} else 32,
        )
        for col in columns
    }
    print("  ".join(col.ljust(widths[col]) for col in columns), file=file)
    print("  ".join("-" * widths[col] for col in columns), file=file)
    for row in rows:
        cells = []
        for col in columns:
            value = normalize_text(row.get(col))
            if len(value) > widths[col]:
                value = value[: widths[col] - 1] + "…"
            cells.append(value.ljust(widths[col]))
        print("  ".join(cells), file=file)


def command_init(args: argparse.Namespace) -> None:
    config_path = args.config.expanduser()
    if config_path.exists() and not args.force:
        print(f"Config already exists: {config_path}")
        print("Use --force to replace it.")
        return
    keys_file = args.keys_file.expanduser()
    if not keys_file.exists():
        platform_text, support_text = platform_support_message()
        raise SystemExit(
            f"Key file not found: {display_path(keys_file, args.show_paths)}\n"
            f"Host: {platform_text}\n"
            f"Support: {support_text}\n\n"
            + key_setup_hint(Path(__file__).resolve())
        )
    account_dir = choose_account_dir(args.account_dir, args.show_paths)
    keys = parse_keys(keys_file)
    secure_write_config(config_path, account_dir, keys)
    print(f"Saved secure WeChat config: {display_path(config_path, args.show_paths)}")
    print(f"Account dir: {display_path(account_dir, args.show_paths)}")
    print("Keys imported: " + ", ".join(name for name in REQUIRED_DBS if name in keys))


def command_doctor(args: argparse.Namespace) -> None:
    sqlcipher = shutil.which("sqlcipher")
    platform_text, support_text = platform_support_message()
    print(f"platform: {platform_text}")
    print(f"support_status: {support_text}")
    print(f"sqlcipher: {sqlcipher or 'missing'}")
    print(f"config: {display_path(args.config.expanduser(), args.show_paths)}")
    if args.config.expanduser().exists():
        config = load_config(args.config.expanduser())
        account_dir = Path(config["account_dir"]).expanduser()
        keys = config["keys"]
        print(f"account_dir: {display_path(account_dir, args.show_paths)}")
        print(f"config_mode: {oct(args.config.expanduser().stat().st_mode & 0o777)}")
        print("keys_present: " + ", ".join(name for name in REQUIRED_DBS if name in keys))
        missing_keys = [name for name in REQUIRED_DBS if name not in keys]
        if missing_keys:
            print("keys_missing: " + ", ".join(missing_keys))
            print("next_step: regenerate keys, then run init --force")
        if not account_dir.exists():
            print("account_status: missing")
            print("next_step: log in to the macOS desktop client or rerun init with --account-dir")
    else:
        print("config_status: missing")
        if args.keys_file.expanduser().exists():
            print(f"import_candidate: {display_path(args.keys_file.expanduser(), args.show_paths)}")
            print("next_step: run init to import the local key file")
        else:
            print(f"key_file_status: missing ({display_path(args.keys_file.expanduser(), args.show_paths)})")
            if platform.system() == "Darwin" and platform.machine() == "arm64":
                print("next_step: run scripts/wechat_key_extractor.sh after SIP is disabled")
            else:
                print("next_step: use a supported macOS Apple Silicon host; Windows WeChat 4.x needs a separate Weixin.dll route")
        candidates = detect_account_dirs()
        print(f"detected_accounts: {len(candidates)}")
        for candidate in candidates:
            print(f"  {display_path(candidate, args.show_paths)}")
        if candidates and not args.show_paths:
            print("Run again with --show-paths to reveal full local paths.")


def command_sessions(args: argparse.Namespace) -> None:
    env = load_environment(args)
    rows = build_session_rows(
        env["sessions"],
        env["contacts"],
        env["table_map"],
        include_empty=args.include_empty,
    )
    rows = rows[: args.limit]
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    print_table(rows, ["time", "display", "username", "message_db", "summary"])


def command_messages(args: argparse.Namespace) -> None:
    env = load_environment(args)
    session_rows = build_session_rows(
        env["sessions"],
        env["contacts"],
        env["table_map"],
        include_empty=False,
    )
    session = find_session(args.user, session_rows)
    message_db_names = [name for name in session["message_db"].split(",") if name]
    if not message_db_names:
        raise SystemExit(f"Session has no message table: {session['username']}")

    table = msg_table_name(session["username"])
    rows = []
    for message_db_name in message_db_names:
        db = env["message_dbs_by_name"][message_db_name]
        db_rows = run_sql(
            db,
            f"""
            SELECT local_id, local_type, sort_seq, create_time, real_sender_id, source,
                   message_content, compress_content
            FROM {quote_identifier(table)}
            ORDER BY sort_seq DESC, create_time DESC
            LIMIT {int(args.limit)}
            """,
        )
        for row in db_rows:
            row["_message_db"] = message_db_name
            rows.append(row)

    rows.sort(key=lambda row: (int(row.get("sort_seq") or 0), int(row.get("create_time") or 0)), reverse=True)
    rows = rows[: int(args.limit)]
    if args.oldest_first:
        rows = list(reversed(rows))

    messages = [
        decode_message(row, session["username"], env["contacts"])
        for row in rows
    ]
    if args.output:
        output = args.output.expanduser()
        output.parent.mkdir(parents=True, exist_ok=True)
        if args.json:
            output.write_text(
                json.dumps({"session": session, "messages": messages}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        else:
            output.write_text(format_messages_text(session, messages), encoding="utf-8")
        print(f"Wrote {len(messages)} messages to {output}")
        return

    if args.json:
        print(json.dumps({"session": session, "messages": messages}, ensure_ascii=False, indent=2))
        return

    print(format_messages_text(session, messages), end="")


def format_messages_text(session: dict, messages: list[dict]) -> str:
    lines = [f"{session['display']}  {session['username']}  {session['message_db']}"]
    for msg in messages:
        sender = f" {msg['sender']}:" if msg["sender"] else ""
        text = msg["text"].replace("\n", "\n    ")
        lines.append(f"[{msg['time']}]#{msg['local_id']} type={msg['local_type']}{sender} {text}")
    return "\n".join(lines) + "\n"


def command_export(args: argparse.Namespace) -> None:
    if not args.output:
        safe_name = re.sub(r"[^\w.@-]+", "_", args.user, flags=re.UNICODE).strip("_") or "wechat"
        suffix = "json" if args.json else "txt"
        args.output = DEFAULT_EXPORT_DIR / f"{safe_name}_messages.{suffix}"
    args.oldest_first = True
    command_messages(args)


def load_environment(args: argparse.Namespace) -> dict:
    config = load_or_init_config(args)
    keys = config["keys"]
    account_dir = Path(config["account_dir"]).expanduser()
    session_db = load_db(account_dir, keys, "session.db")
    contact_db = load_db(account_dir, keys, "contact.db")
    message_dbs = [
        load_db(account_dir, keys, "message_0.db"),
        load_db(account_dir, keys, "message_1.db"),
    ]
    return {
        "contacts": load_contacts(contact_db),
        "sessions": load_sessions(session_db),
        "table_map": list_msg_tables(message_dbs),
        "message_dbs_by_name": {db.logical_name: db for db in message_dbs},
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read local macOS WeChat SQLCipher chat DBs.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_FILE)
    parser.add_argument("--keys-file", type=Path, default=DEFAULT_KEYS_FILE)
    parser.add_argument("--account-dir", type=Path, default=None)
    parser.add_argument("--show-paths", action="store_true", help="Show full local account paths in diagnostics")
    parser.add_argument("--json", action="store_true", help="Output JSON")

    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="Import WeChat DB keys into a chmod 600 local config")
    init.add_argument("--force", action="store_true", help="Replace existing config")
    init.set_defaults(func=command_init)

    doctor = subparsers.add_parser("doctor", help="Check dependencies, account paths, and secret config")
    doctor.set_defaults(func=command_doctor)

    sessions = subparsers.add_parser("sessions", help="List recent sessions")
    sessions.add_argument("--limit", type=int, default=20)
    sessions.add_argument("--include-empty", action="store_true", help="Include sessions without message table")
    sessions.set_defaults(func=command_sessions)

    messages = subparsers.add_parser("messages", help="Show recent messages from one session")
    messages.add_argument("--user", required=True, help="Username or unique display-name fragment")
    messages.add_argument("--limit", type=int, default=20)
    messages.add_argument("--oldest-first", action="store_true")
    messages.add_argument("--output", type=Path, help="Write output to a file")
    messages.set_defaults(func=command_messages)

    read = subparsers.add_parser("read", help="Alias for messages")
    read.add_argument("--user", required=True, help="Username or unique display-name fragment")
    read.add_argument("--limit", type=int, default=50)
    read.add_argument("--oldest-first", action="store_true")
    read.add_argument("--output", type=Path, help="Write output to a file")
    read.set_defaults(func=command_messages)

    export = subparsers.add_parser("export", help="Export one session to a text or JSON file")
    export.add_argument("--user", required=True, help="Username or unique display-name fragment")
    export.add_argument("--limit", type=int, default=10000)
    export.add_argument("--output", type=Path, help="Destination file")
    export.set_defaults(func=command_export)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except BrokenPipeError:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

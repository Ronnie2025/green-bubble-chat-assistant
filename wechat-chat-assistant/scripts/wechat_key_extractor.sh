#!/bin/bash
# WeChat DB Key Extractor
# For macOS WeChat 4.x on Apple Silicon. SIP must be disabled before running.
# Captured keys are written only to local files and are not printed.

set -euo pipefail

KEYS_FILE="${1:-$HOME/Documents/wechat_keys.txt}"
TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/wechat-key-extractor.XXXXXX")"
HOOK_SCRIPT="$TMP_DIR/wx_key_hook.py"
CAPTURE_FILE="$TMP_DIR/captured_keys.txt"
HOST_OS="${GBCA_UNAME_S:-$(uname -s 2>/dev/null || echo unknown)}"
HOST_ARCH="${GBCA_UNAME_M:-$(uname -m 2>/dev/null || echo unknown)}"

cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

mkdir -p "$(dirname "$KEYS_FILE")"
touch "$CAPTURE_FILE"
chmod 600 "$CAPTURE_FILE"

if [[ "$HOST_OS" != "Darwin" ]]; then
  echo "[-] Unsupported platform: $HOST_OS/$HOST_ARCH"
  echo "    This extractor is only for macOS Apple Silicon WeChat 4.x."
  echo "    Do not use it for Windows WeChat."
  echo "    Windows WeChat 4.x may use Weixin.exe and Weixin.dll instead of the older WeChatWin.dll module."
  echo "    A Windows extractor must diagnose that process/module layout separately."
  exit 1
fi

if [[ "$HOST_ARCH" != "arm64" ]]; then
  echo "[-] Unsupported architecture: $HOST_OS/$HOST_ARCH"
  echo "    This extractor is intended for Apple Silicon Macs only."
  echo "    It will not attach to Intel macOS, Windows, Linux, WSL, or Docker environments."
  exit 1
fi

if ! command -v lldb >/dev/null 2>&1; then
  echo "[-] lldb not found. Install Xcode Command Line Tools first: xcode-select --install"
  exit 1
fi

if ! command -v sqlcipher >/dev/null 2>&1; then
  echo "[-] sqlcipher not found. Install it first: brew install sqlcipher"
  exit 1
fi

if command -v csrutil >/dev/null 2>&1; then
  SIP_STATUS="$(csrutil status 2>/dev/null || true)"
  if ! echo "$SIP_STATUS" | grep -qi "disabled"; then
    echo "[-] SIP does not appear to be disabled."
    echo "    Disable SIP in Recovery OS first, restart into macOS, then run this script again."
    echo "    Keep SIP disabled only for key extraction, then re-enable it after import and read verification."
    exit 1
  fi
fi

cat > "$HOOK_SCRIPT" <<'PYEOF'
import lldb
import os
import struct

_pending = {}
_seen = set()

def _capture(hex_key):
    path = os.environ.get("WX_KEY_CAPTURE")
    if not path or hex_key in _seen:
        return
    _seen.add(hex_key)
    with open(path, "a", encoding="utf-8") as f:
        f.write(hex_key + "\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    print(f"[+] Captured candidate key #{len(_seen)}")

def on_entry(frame, bp_loc, extra_args, internal_dict):
    process = frame.GetThread().GetProcess()
    err = lldb.SBError()
    x5 = frame.FindRegister("x5").GetValueAsUnsigned()
    x6 = frame.FindRegister("x6").GetValueAsUnsigned()
    x7 = frame.FindRegister("x7").GetValueAsUnsigned()
    sp = frame.FindRegister("sp").GetValueAsUnsigned()
    lr = frame.FindRegister("lr").GetValueAsUnsigned()
    raw = process.ReadMemory(sp, 8, err)
    if not err.Success():
        return False
    dklen = struct.unpack_from("<Q", raw)[0]
    if dklen != 32 or x5 not in (1, 5) or x6 < 64000:
        return False
    tid = frame.GetThread().GetThreadID()
    _pending[tid] = (x7, dklen)
    bp = process.GetTarget().BreakpointCreateByAddress(lr)
    bp.SetOneShot(True)
    bp.SetThreadID(tid)
    bp.SetScriptCallbackFunction("wx_key_hook.on_return")
    return False

def on_return(frame, bp_loc, extra_args, internal_dict):
    tid = frame.GetThread().GetThreadID()
    entry = _pending.pop(tid, None)
    if entry is None:
        return False
    x7, dklen = entry
    process = frame.GetThread().GetProcess()
    err = lldb.SBError()
    dk = process.ReadMemory(x7, dklen, err)
    if err.Success() and dk and any(b != 0 for b in dk):
        _capture(dk.hex())
    return False

def __lldb_init_module(debugger, internal_dict):
    target = debugger.GetSelectedTarget()
    bp = target.BreakpointCreateByName("CCKeyDerivationPBKDF")
    if not bp.IsValid() or bp.GetNumLocations() == 0:
        print("[-] CCKeyDerivationPBKDF not found. Confirm SIP is disabled and WeChat is launching fresh.")
        return
    bp.SetScriptCallbackFunction("wx_key_hook.on_entry")
    print(f"[*] Breakpoint set at {bp.GetNumLocations()} location(s).")
    print("[*] Log in to WeChat now. Candidate keys will be captured without printing the key values.")
    print("[*] After login finishes and no new key appears for a few seconds:")
    print("    1. Press Ctrl+C in this terminal")
    print("    2. At the (lldb) prompt, run: process detach")
    print("    3. Then run: quit")
PYEOF

echo "================================================"
echo " WeChat DB Key Extractor"
echo "================================================"
echo ""
echo "Output file:"
echo "  $KEYS_FILE"
echo ""
echo "Supported host detected:"
echo "  $HOST_OS/$HOST_ARCH"
echo ""
echo "Before continuing, log out of WeChat if it is already logged in."
echo "Keys are derived during login, so an already logged-in session usually cannot be captured."
echo "The script will close and reopen WeChat, attach LLDB, and then you must log in again."
echo ""
read -r -p "Press Enter to close WeChat, reopen it, and attach LLDB..."

echo "[1/3] Closing existing WeChat process..."
pkill -x WeChat 2>/dev/null || true
sleep 1

echo "[2/3] Starting WeChat..."
open -a WeChat

echo "[3/3] Waiting for WeChat process..."
PID=""
for _ in $(seq 1 30); do
  sleep 1
  PID="$(pgrep -x WeChat 2>/dev/null | head -1 || true)"
  if [[ -n "$PID" ]]; then
    echo "    WeChat PID: $PID"
    break
  fi
done

if [[ -z "$PID" ]]; then
  echo "[-] WeChat did not start."
  exit 1
fi

export WX_KEY_CAPTURE="$CAPTURE_FILE"

echo ""
echo "--- LLDB session starts ---"
echo "Go to WeChat and scan QR code or enter password now."
echo "When login is done, follow the LLDB prompt instructions to detach and quit."
echo ""

lldb -p "$PID" \
  -o "command script import $HOOK_SCRIPT" \
  -o "process continue"

mapfile -t KEYS < <(grep -oE '^[0-9a-f]{64}$' "$CAPTURE_FILE" | sort -u)

if [[ "${#KEYS[@]}" -eq 0 ]]; then
  echo "[-] No candidate keys were captured."
  echo "    Make sure SIP is disabled and WeChat was logged in after LLDB attached."
  exit 1
fi

DB_DIRS=()
while IFS= read -r dir; do
  DB_DIRS+=("$dir")
done < <(find "$HOME/Library/Containers/com.tencent.xinWeChat" -type d -name "db_storage" 2>/dev/null | sort)

if [[ "${#DB_DIRS[@]}" -eq 0 ]]; then
  echo "[-] No WeChat db_storage directory found."
  exit 1
fi

TMP_KEYS_FILE="$KEYS_FILE.tmp"
{
  echo "# WeChat DB Keys - $(date)"
  echo "# SQLCipher 4: page_size=4096, kdf_iter=256000, HMAC_SHA512, PBKDF2_HMAC_SHA512"
  echo ""
} > "$TMP_KEYS_FILE"
chmod 600 "$TMP_KEYS_FILE"

MATCHED=0
for DB_DIR in "${DB_DIRS[@]}"; do
  while IFS= read -r DB; do
    DBNAME="$(basename "$DB")"
    case "$DBNAME" in
      session.db|contact.db|message_0.db|message_1.db) ;;
      *) continue ;;
    esac
    for KEY in "${KEYS[@]}"; do
      RESULT="$(
        printf "PRAGMA key=\"x'%s'\";\nPRAGMA cipher_page_size=4096;\nPRAGMA kdf_iter=256000;\nPRAGMA cipher_hmac_algorithm=HMAC_SHA512;\nPRAGMA cipher_kdf_algorithm=PBKDF2_HMAC_SHA512;\nSELECT count(*) FROM sqlite_master;\n" "$KEY" \
          | sqlcipher "$DB" 2>&1 || true
      )"
      if echo "$RESULT" | grep -qE '^[0-9]+$'; then
        echo "[+] Matched $DBNAME"
        echo "$DBNAME = x'$KEY'" >> "$TMP_KEYS_FILE"
        MATCHED=$((MATCHED + 1))
        break
      fi
    done
  done < <(find "$DB_DIR" -name "*.db" -not -name "*-wal" -not -name "*-shm" | sort)
done

if [[ "$MATCHED" -eq 0 ]]; then
  rm -f "$TMP_KEYS_FILE"
  echo "[-] Captured keys did not open the required WeChat databases."
  exit 1
fi

mv "$TMP_KEYS_FILE" "$KEYS_FILE"
chmod 600 "$KEYS_FILE"

echo "================================================"
echo "Done. Key mapping saved locally:"
echo "  $KEYS_FILE"
echo "No key values were printed."
echo "Next command:"
echo "  python3 \"\$HOME/.codex/skills/wechat-chat-assistant/scripts/wechat_chat_assistant.py\" init"
echo "================================================"

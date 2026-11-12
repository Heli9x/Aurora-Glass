#!/bin/bash

filey_admin_state() {
    python3 - "$1/.filey-users.json" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
if path.is_symlink() and not path.exists():
    print('The account database is a broken symlink; refusing to overwrite it.', file=sys.stderr)
    sys.exit(2)
try:
    data = json.loads(path.read_text(encoding='utf-8'))
except FileNotFoundError:
    sys.exit(1)
except (OSError, ValueError) as error:
    print(f'Cannot read the existing account database: {error}', file=sys.stderr)
    sys.exit(2)
if (not isinstance(data, dict) or not isinstance(data.get('users'), dict)
        or not isinstance(data.get('secret'), str) or not data['secret']
        or any(not isinstance(user, dict) or not user.get('username')
               for user in data['users'].values())):
    print('The existing account database is invalid; refusing to overwrite it.', file=sys.stderr)
    sys.exit(2)
sys.exit(0 if any(user.get('role') == 'admin' and not user.get('disabled')
                  for user in data['users'].values()) else 1)
PY
}

filey_setup_admin() {
    local install_dir="$1" storage_dir="$2" service_user="$3" status username retry
    if filey_admin_state "$storage_dir"; then
        echo ">> Existing administrator found; preserving accounts."
        return
    else
        status=$?
        if [[ "$status" -ne 1 ]]; then return "$status"; fi
    fi

    echo ">> Create the first Filey administrator."
    while true; do
        if ! read -r -p "Administrator username [admin]: " username; then
            echo "Administrator setup requires interactive input." >&2
            return 1
        fi
        username="${username:-admin}"
        if (
            cd "$install_dir"
            sudo -u "$service_user" env FILEY_STORAGE_DIR="$storage_dir" \
                "$install_dir/.venv/bin/python3" -m backend.auth create-admin --storage-dir "$storage_dir" -- "$username"
        ); then
            return
        fi
        echo "Administrator creation failed." >&2
        if ! read -r -p "Try again? [y/N]: " retry || [[ ! "$retry" =~ ^[Yy]([Ee][Ss])?$ ]]; then
            return 1
        fi
    done
}

filey_validate_url() {
    python3 - "$1" "$2" <<'PY'
import ipaddress
import re
import sys
from urllib.parse import urlsplit

value, kind = sys.argv[1:]
if kind == 'api' and value == '/api':
    print(value)
    sys.exit(0)
if any(char.isspace() or ord(char) < 32 for char in value) or '?' in value or '#' in value:
    sys.exit(1)
try:
    url = urlsplit(value)
    port = url.port
except ValueError:
    sys.exit(1)
if (url.scheme != 'https' or not url.hostname or url.username is not None
        or url.password is not None or url.query or url.fragment
        or not re.fullmatch(r'[A-Za-z0-9.\-\[\]:]+', url.netloc)
        or url.netloc.endswith(':') or port == 0):
    sys.exit(1)
try:
    address = ipaddress.ip_address(url.hostname)
    host = f'[{address}]' if address.version == 6 else str(address)
except ValueError:
    labels = url.hostname.rstrip('.').split('.')
    if (len(url.hostname) > 253 or any(
            not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label)
            for label in labels)):
        sys.exit(1)
    host = url.hostname
if kind == 'origin' and url.path not in ('', '/'):
    sys.exit(1)
if kind == 'api' and url.path not in ('/api', '/api/'):
    sys.exit(1)
print(f"https://{host}{f':{port}' if port and port != 443 else ''}"
      f"{'/api' if kind == 'api' else ''}")
PY
}

filey_prompt_url() {
    local prompt="$1" kind="$2" default="$3" value
    while true; do
        if [[ -n "$default" ]]; then
            if ! read -r -p "$prompt [$default]: " value; then
                echo "URL configuration requires interactive input." >&2
                return 1
            fi
            value="${value:-$default}"
        else
            if ! read -r -p "$prompt: " value; then
                echo "URL configuration requires interactive input." >&2
                return 1
            fi
        fi
        if FILEY_PROMPT_RESULT="$(filey_validate_url "$value" "$kind")"; then
            return
        fi
        if [[ "$kind" == origin ]]; then
            echo "Invalid origin. Use an HTTPS origin without a path, query, or fragment." >&2
        else
            echo "Invalid API URL. Use /api or an HTTPS URL ending in /api." >&2
        fi
    done
}

#!/bin/bash
set -euo pipefail

if [[ "$EUID" -ne 0 ]]; then
  echo "Run this installer with sudo: sudo bash tools/setup_sudo.sh" >&2
  exit 1
fi

PROJECT_USER="${SUDO_USER:-}"
if [[ ! "$PROJECT_USER" =~ ^[a-zA-Z0-9_.-]+$ ]] || ! id "$PROJECT_USER" >/dev/null 2>&1; then
  echo "Could not determine the project user. Run this with sudo from that user's login." >&2
  exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ "$ROOT" == *$'\n'* ]]; then
  echo "Project path cannot contain a newline." >&2
  exit 1
fi

escape_sed_replacement() {
  printf '%s' "$1" | sed 's/[\\&|]/\\&/g'
}

printf -v quoted_project_dir '%q' "$ROOT"
printf -v quoted_project_user '%q' "$PROJECT_USER"
project_dir="$(escape_sed_replacement "$quoted_project_dir")"
project_user="$(escape_sed_replacement "$quoted_project_user")"
helper_tmp="$(mktemp)"
sudoers_tmp="$(mktemp)"
tmpfiles_tmp="$(mktemp)"
trap 'rm -f "$helper_tmp" "$sudoers_tmp" "$tmpfiles_tmp"' EXIT

sed -e "s|__PROJECT_DIR__|$project_dir|g" \
    -e "s|__PROJECT_USER__|$project_user|g" \
    "$ROOT/tools/intellivpn_ctl.sh" > "$helper_tmp"
install -o root -g root -m 0755 "$helper_tmp" /usr/local/sbin/intellivpn-ctl

printf 'd /run/intellivpn 0755 root root -\n' > "$tmpfiles_tmp"
install -o root -g root -m 0644 "$tmpfiles_tmp" /etc/tmpfiles.d/intellivpn.conf
mkdir -p /run/intellivpn
chmod 0755 /run/intellivpn

printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/intellivpn-ctl\n' "$PROJECT_USER" > "$sudoers_tmp"
visudo -cf "$sudoers_tmp"
install -o root -g root -m 0440 "$sudoers_tmp" /etc/sudoers.d/intellivpn
visudo -cf /etc/sudoers.d/intellivpn

echo "OK: installed /usr/local/sbin/intellivpn-ctl and sudoers rule for $PROJECT_USER."

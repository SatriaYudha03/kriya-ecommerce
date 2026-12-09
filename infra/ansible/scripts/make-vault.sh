#!/usr/bin/env bash
# Membuat group_vars/vps/vault.yml (TERENKRIPSI) dari file .env yang SUDAH ada di VPS.
# Isi rahasia tidak pernah ditampilkan di layar maupun disimpan tanpa enkripsi.
set -euo pipefail
cd "$(dirname "$0")/.."

PASS_FILE="${HOME}/.kriya_vault_pass"
SSH_KEY="${HOME}/.ssh/id_satria_lab"
HOST="deployer@191.222.34.2"

if [ ! -f "$PASS_FILE" ]; then
  echo "Password vault belum ada. Buat dulu dengan:"
  echo "  openssl rand -base64 24 > $PASS_FILE && chmod 600 $PASS_FILE"
  exit 1
fi

mkdir -p group_vars/vps
ssh -i "$SSH_KEY" "$HOST" 'cat ~/kriya-ecommerce/.env' \
  | python3 -c 'import sys, json; print(json.dumps({"kriya_env_file": sys.stdin.read()}))' \
  | ansible-vault encrypt --encrypt-vault-id default --vault-password-file "$PASS_FILE" --output group_vars/vps/vault.yml -

echo "Selesai: group_vars/vps/vault.yml (terenkripsi, isinya tidak ditampilkan)."

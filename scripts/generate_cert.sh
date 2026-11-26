#!/bin/sh
# SPDX-License-Identifier: MIT
# Generate a self-signed TLS certificate with dynamic local hostname & IP SANs.

set -eu

SCRIPT_DIR="$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
PROJECT_DIR="$(CDPATH='' cd -- "${SCRIPT_DIR}/.." && pwd)"
CERT_DIR="${1:-${PROJECT_DIR}/certs}"
CERT_FILE="${CERT_DIR}/server.crt"
KEY_FILE="${CERT_DIR}/server.key"

if ! command -v openssl >/dev/null 2>&1; then
    echo "Error: openssl is required to generate TLS certificates." >&2
    exit 1
fi

mkdir -p "${CERT_DIR}"

HOST_NAME="$(hostname 2>/dev/null || echo localhost)"
SAN_LIST="DNS:localhost,DNS:${HOST_NAME},IP:127.0.0.1"

if command -v ip >/dev/null 2>&1; then
    for ip_addr in $(ip -4 -o addr show scope global 2>/dev/null | awk '{print $4}' | cut -d/ -f1); do
        SAN_LIST="${SAN_LIST},IP:${ip_addr}"
    done
elif command -v hostname >/dev/null 2>&1; then
    for ip_addr in $(hostname -I 2>/dev/null || true); do
        case "${ip_addr}" in
            *.*) SAN_LIST="${SAN_LIST},IP:${ip_addr}" ;;
        esac
    done
fi

if [ -n "${EXTRA_SAN:-}" ]; then
    SAN_LIST="${SAN_LIST},${EXTRA_SAN}"
fi

openssl req -x509 -newkey rsa:2048 -nodes \
    -keyout "${KEY_FILE}" \
    -out "${CERT_FILE}" \
    -days 825 \
    -subj "/CN=${HOST_NAME}" \
    -addext "subjectAltName=${SAN_LIST}"

chmod 600 "${KEY_FILE}"
chmod 644 "${CERT_FILE}"

echo "Generated TLS certificate:"
echo "  Cert: ${CERT_FILE}"
echo "  Key:  ${KEY_FILE}"
echo "  SANs: ${SAN_LIST}"

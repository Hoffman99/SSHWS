#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
NOMBRE=${1:-s1}
[[ "$NOMBRE" =~ ^s[0-9]+$ ]] || { echo "Nombre inválido"; exit 1; }
umask 077
mkdir -p certs
if [[ -e "certs/$NOMBRE.key" || -e "certs/$NOMBRE.crt" ]]; then
    echo "El certificado o la llave ya existe; no se sobrescriben."
    exit 1
fi
openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
    -keyout "certs/$NOMBRE.key" -out "certs/$NOMBRE.crt" \
    -subj "/CN=$NOMBRE" -addext "subjectAltName=DNS:$NOMBRE"
openssl x509 -in "certs/$NOMBRE.crt" -noout -fingerprint -sha256

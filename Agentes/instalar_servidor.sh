#!/bin/bash
# Prepara una instancia local sin modificar el sistema operativo.
set -euo pipefail
cd "$(dirname "$0")"
NOMBRE=${1:-s1}
[[ "$NOMBRE" =~ ^s[0-9]+$ ]] || { echo "Nombre inválido"; exit 1; }
command -v python3 >/dev/null
command -v openssl >/dev/null
umask 077
if [[ -e config_servidor.json ]]; then
    echo "Ya existe config_servidor.json; no se sobrescribe."
    exit 1
fi
if [[ ! -f "certs/$NOMBRE.crt" || ! -f "certs/$NOMBRE.key" ]]; then
    bash generar_certificado.sh "$NOMBRE"
fi
python3 - "$NOMBRE" <<'PYCFG'
import json, secrets, sys
nombre = sys.argv[1]
config = dict(nombre=nombre, host="127.0.0.1", puerto=8443,
              token=secrets.token_hex(32), certificado=f"certs/{nombre}.crt", llave=f"certs/{nombre}.key")
with open("config_servidor.json", "x", encoding="utf-8") as archivo:
    json.dump(config, archivo, indent=4)
PYCFG
echo "Configuración local creada. No se han instalado servicios ni concedido privilegios."

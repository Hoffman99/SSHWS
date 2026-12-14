import socket
import ssl
import json
import threading
import hmac
import re
import shutil
import sys
from pathlib import Path

MAX_SOLICITUD = 4096
TIMEOUT_SOLICITUD = 10
OPERACIONES = frozenset({"hostname", "uptime", "disk", "memory"})


def respuesta(codigo, estado, retorno=None, salida="", error=""):
    return dict(codigo=codigo, estado=estado, retorno=retorno, salida=salida, error=error)


def consultar(operacion):
    if operacion == "hostname":
        return socket.gethostname()
    if operacion == "uptime":
        segundos = int(float(Path("/proc/uptime").read_text().split()[0]))
        return f"Tiempo activo: {segundos} s"
    if operacion == "disk":
        total, usado, libre = shutil.disk_usage("/")
        return f"Disco /: total={total // 2**20} MiB, usado={usado // 2**20} MiB, libre={libre // 2**20} MiB"
    if operacion == "memory":
        valores = {}
        for linea in Path("/proc/meminfo").read_text().splitlines():
            clave, _, valor = linea.partition(":")
            if clave in {"MemTotal", "MemAvailable"}:
                valores[clave] = int(valor.split()[0]) // 1024
        return f"RAM: total={valores['MemTotal']} MiB, disponible={valores['MemAvailable']} MiB"
    raise ValueError("Operación no permitida")


def procesar(mensaje, config):
    try:
        solicitud = json.loads(mensaje.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return respuesta(400, "JSON_INVALIDO")
    if not isinstance(solicitud, dict):
        return respuesta(400, "JSON_INVALIDO")
    token = solicitud.get("token")
    if not isinstance(token, str) or not hmac.compare_digest(token.encode(), config["token"].encode()):
        return respuesta(401, "NO_AUTORIZADO")
    if solicitud.get("servidor") != config["nombre"]:
        return respuesta(422, "SERVIDOR_INCORRECTO")
    if solicitud.get("tipo") == "ping":
        return respuesta(200, "OK", salida="pong")
    if solicitud.get("tipo") != "comando":
        return respuesta(400, "TIPO_DESCONOCIDO")
    operacion = solicitud.get("comando")
    if not isinstance(operacion, str) or operacion not in OPERACIONES:
        return respuesta(403, "OPERACION_NO_PERMITIDA")
    try:
        return respuesta(200, "OK", retorno=0, salida=consultar(operacion))
    except (OSError, ValueError, KeyError):
        return respuesta(500, "ERROR_CONSULTA")


def manejo_cliente(sock, contexto, config, cupos):
    try:
        with sock:
            sock.settimeout(TIMEOUT_SOLICITUD)
            with contexto.wrap_socket(sock, server_side=True) as conexion:
                with conexion.makefile("rb") as archivo:
                    linea = archivo.readline(MAX_SOLICITUD + 2)
                if not linea:
                    return
                if len(linea) > MAX_SOLICITUD + 1 or not linea.endswith(b"\n"):
                    resp = respuesta(413, "SOLICITUD_INVALIDA")
                else:
                    resp = procesar(linea, config)
                conexion.sendall((json.dumps(resp) + "\n").encode())
    except (OSError, ssl.SSLError):
        pass
    finally:
        cupos.release()


def main():
    ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("config_servidor.json")
    with ruta.open(encoding="utf-8") as archivo:
        config = json.load(archivo)
    if not re.fullmatch(r"s[0-9]+", config["nombre"]):
        raise SystemExit("Nombre inválido")
    if len(config["token"]) < 32 or config["token"].startswith("REEMPLAZAR"):
        raise SystemExit("Configura un token de acceso")
    contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    contexto.minimum_version = ssl.TLSVersion.TLSv1_2
    contexto.load_cert_chain(str(ruta.parent / config["certificado"]), str(ruta.parent / config["llave"]))
    cupos = threading.BoundedSemaphore(8)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as servidor:
        servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        servidor.bind((config["host"], config["puerto"]))
        servidor.listen(8)
        print(f"Agente {config['nombre']} escuchando en {config['host']}:{config['puerto']} (TLS)", flush=True)
        while True:
            sock, _ = servidor.accept()
            if not cupos.acquire(blocking=False):
                sock.close()
                continue
            threading.Thread(target=manejo_cliente, args=(sock, contexto, config, cupos), daemon=True).start()


if __name__ == "__main__":
    main()

import json
import socket
import ssl
import re
import os
import tempfile
from pathlib import Path
from threading import Lock
from concurrent.futures import ThreadPoolExecutor
from firewall import OPERACIONES

RUTA_CATALOGO = Path(__file__).resolve().with_name("conf_server.conf")
candado = Lock()


def resultado(nombre, codigo, estado, retorno=None, salida="", error=""):
    return dict(servidor=nombre, codigo=codigo, estado=estado, retorno=retorno, salida=salida, error=error)


def cargar_catalogo():
    if not RUTA_CATALOGO.exists():
        return {}
    with RUTA_CATALOGO.open(encoding="utf-8") as archivo:
        datos = json.load(archivo)
    if not isinstance(datos, dict):
        raise ValueError("Catálogo inválido")
    for nombre, srv in datos.items():
        if not re.fullmatch(r"s[0-9]+", nombre) or not isinstance(srv, dict):
            raise ValueError("Entrada inválida en catálogo")
    return datos


def listar():
    with candado:
        datos = cargar_catalogo()
    return [dict(servidor=n, ip=s["ip"], puerto=s["puerto"], activo=s["estado"]) for n,s in datos.items()]


def cambiar_estado(nombre, estado):
    with candado:
        datos = cargar_catalogo()
        if nombre not in datos:
            return resultado(nombre, 404, "NO_ENCONTRADO")
        datos[nombre]["estado"] = estado
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=RUTA_CATALOGO.parent, delete=False) as f:
            temporal = Path(f.name)
            json.dump(datos, f, indent=4)
        try:
            os.replace(temporal, RUTA_CATALOGO)
        finally:
            temporal.unlink(missing_ok=True)
    return resultado(nombre, 200, "ACTIVADO" if estado else "DESACTIVADO")


def enviar(nombre, srv, tipo, comando=""):
    if tipo not in {"ping", "comando"} or (tipo == "comando" and comando not in OPERACIONES):
        return resultado(nombre, 403, "OPERACION_NO_PERMITIDA")
    try:
        token = srv["token"]
        if not isinstance(token, str) or len(token) < 32 or token.startswith("REEMPLAZAR"):
            raise ValueError("Token sin configurar")
        contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        contexto.minimum_version = ssl.TLSVersion.TLSv1_2
        contexto.load_verify_locations(str(RUTA_CATALOGO.parent / srv["certificado"]))
        solicitud = dict(servidor=nombre, token=token, tipo=tipo, comando=comando)
        with socket.create_connection((srv["ip"], srv["puerto"]), timeout=5) as sock:
            with contexto.wrap_socket(sock, server_hostname=nombre) as conexion:
                conexion.settimeout(10)
                conexion.sendall((json.dumps(solicitud) + "\n").encode())
                with conexion.makefile("rb") as archivo:
                    linea = archivo.readline(65537)
        if not linea.endswith(b"\n") or len(linea) > 65536:
            return resultado(nombre, 502, "RESPUESTA_INVALIDA")
        resp = json.loads(linea)
        if not isinstance(resp, dict) or not isinstance(resp.get("codigo"), int):
            return resultado(nombre, 502, "RESPUESTA_INVALIDA")
        return resultado(nombre, resp["codigo"], resp.get("estado", ""), resp.get("retorno"), resp.get("salida", ""), resp.get("error", ""))
    except ssl.SSLCertVerificationError:
        return resultado(nombre, 495, "CERTIFICADO_INVALIDO")
    except (socket.timeout, TimeoutError):
        return resultado(nombre, 504, "SIN_RESPUESTA")
    except (OSError, ssl.SSLError):
        return resultado(nombre, 503, "SIN_CONEXION")
    except (ValueError, TypeError, KeyError):
        return resultado(nombre, 400, "CONFIGURACION_O_RESPUESTA_INVALIDA")


def cliente(nombre, comando=""):
    with candado:
        datos = cargar_catalogo()
    if nombre == "check":
        destinos = list(datos)
        tipo = "ping"
    elif comando not in OPERACIONES:
        return [resultado(nombre, 403, "OPERACION_NO_PERMITIDA")]
    elif nombre == "all":
        destinos = [n for n,s in datos.items() if s["estado"]]
        tipo = "comando"
    elif nombre not in datos:
        return [resultado(nombre, 404, "NO_ENCONTRADO")]
    elif not datos[nombre]["estado"]:
        return [resultado(nombre, 409, "INACTIVO")]
    else:
        destinos = [nombre]
        tipo = "comando"
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda n: enviar(n, datos[n], tipo, comando), destinos))

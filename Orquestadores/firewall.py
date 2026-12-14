import re

OPERACIONES = frozenset({"hostname", "uptime", "disk", "memory"})

def separar_solicitud(entrada):
    coincidencia = re.fullmatch(r"(s[0-9]+|all):([a-z]+)", entrada.strip())
    if coincidencia is None:
        raise ValueError("Formato inválido. Usa servidor:operacion.")
    servidor, operacion = coincidencia.groups()
    if operacion not in OPERACIONES:
        raise ValueError("Operación no permitida.")
    return servidor, operacion

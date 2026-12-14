# Proyecto: NETmonitor

Aplicación en **Python** para la administración y consulta centralizada del estado de servidores Linux mediante un **bot de Telegram**.  
El proyecto está organizado en una arquitectura cliente-servidor dividida en dos componentes: [orquestador](orquestador/) y [agentes](agentes/). El orquestador recibe las solicitudes del usuario y administra el catálogo de servidores, mientras que los agentes atienden consultas de diagnóstico y devuelven sus resultados.

La comunicación se realiza mediante **sockets TCP protegidos con TLS**, utilizando JSON como formato de intercambio de datos. Esta versión se limita a operaciones predefinidas de consulta, sin ejecución arbitraria de comandos del sistema.

Proyecto integrador de la experiencia educativa **Programación en Red**, Facultad de Estadística e Informática, Universidad Veracruzana.

---

## Tabla de contenido

- [Estructura del proyecto](#estructura-del-proyecto)
- [Requisitos](#requisitos)
- [Orquestador](#orquestador)
- [Agentes](#agentes)
- [Funcionamiento del sistema](#funcionamiento-del-sistema)
- [Comandos del bot](#comandos-del-bot)
- [Protocolo de comunicación](#protocolo-de-comunicación)
- [Tecnologías utilizadas](#tecnologías-utilizadas)
- [Autores](#autores)

---

## Estructura del proyecto

```text
NETmonitor/
├─ Orquestadores/
│  ├─ chatbot.py                  # Interfaz de Telegram
│  ├─ Cliente.py                  # Cliente TCP/TLS y catálogo
│  ├─ firewall.py                 # Validación de solicitudes
│  ├─ ignore.example.py           # Plantilla de configuración del bot
│  ├─ conf_server.conf.example    # Plantilla del catálogo
│  └─ requirements.txt             # Dependencias de Python
├─ Agentes/
│  ├─ Servidor.py                  # Servicio de consultas de diagnóstico
│  ├─ instalar_servidor.sh         # Preparación de una instancia local
│  ├─ generar_certificado.sh       # Generación de certificado y llave
│  ├─ config_servidor.example.json # Plantilla de configuración del agente
│  └─ ssh-webservice.service       # Ejemplo de unidad systemd de usuario
├─ .gitignore
└─ README.md
```

---

## Requisitos

### Orquestador

- Python 3.9 o superior.
- [pyTelegramBotAPI](https://pytba.readthedocs.io/).
- Bot creado mediante [BotFather](https://t.me/BotFather).
- Conectividad con Telegram y con los agentes autorizados.

Instalar las dependencias desde la raíz del proyecto:

```bash
python -m pip install -r orquestador/requirements.txt
```

### Agentes

- GNU/Linux.
- Python 3.9 o superior.
- Bash y OpenSSL para la preparación local.
- systemd (opcional).

---

## Orquestador

El orquestador gestiona la comunicación con Telegram y mantiene un catálogo de los agentes que forman parte de la infraestructura.

### Estructura del código

| Archivo | Descripción |
|---|---|
| [chatbot.py](orquestador/chatbot.py) | Recepción y respuesta de mensajes de Telegram. |
| [Cliente.py](orquestador/Cliente.py) | Administración del catálogo y comunicación con los agentes mediante TCP/TLS. |
| [firewall.py](orquestador/firewall.py) | Validación del identificador y de las operaciones disponibles. |
| [requirements.txt](orquestador/requirements.txt) | Dependencia externa del bot. |

### Configuración del bot

Copiar [ignore.example.py](orquestador/ignore.example.py) como `orquestador/ignore.py` y establecer los valores correspondientes:

```python
TOKEN = "TOKEN_DE_TU_BOT"
CHATS_AUTORIZADOS = [123456789]
```

`TOKEN` corresponde al token del bot y `CHATS_AUTORIZADOS` contiene los identificadores numéricos de los chats privados autorizados. El bot no inicia con una lista vacía.

### Catálogo de servidores

Copiar [conf_server.conf.example](orquestador/conf_server.conf.example) como `orquestador/conf_server.conf`. El catálogo utiliza JSON y comienza vacío (`{}`). Cada entrada contiene el identificador del agente, su dirección, puerto, token, certificado público de confianza y estado lógico.

Ejemplo de estructura de una entrada para un agente local de laboratorio:

```json
{
    "s1": {
        "ip": "127.0.0.1",
        "puerto": 8443,
        "token": "REEMPLAZAR_CON_TOKEN_LOCAL",
        "certificado": "certs/s1.crt",
        "estado": true
    }
}
```

El catálogo se administra localmente. Los certificados públicos de los agentes deben obtenerse por un canal de confianza antes de incorporarlos al catálogo. Los tokens del agente se mantienen fuera de Telegram y del repositorio.

### Inicio del orquestador

Una vez configurado el bot y su catálogo:

```bash
python orquestador/chatbot.py
```

---

## Agentes

Cada agente representa una instancia del servicio encargado de responder consultas del orquestador. El módulo [Servidor.py](agentes/Servidor.py) utiliza sockets TCP, TLS e hilos para atender conexiones, y obtiene los datos del sistema mediante la biblioteca estándar de Python.

### Configuración local

El archivo [config_servidor.example.json](agentes/config_servidor.example.json) describe los campos de configuración:

| Campo | Descripción |
|---|---|
| `nombre` | Identificador del agente. |
| `host` | Dirección de escucha. |
| `puerto` | Puerto TCP del servicio. |
| `token` | Secreto compartido con el orquestador. |
| `certificado` | Ruta al certificado del agente. |
| `llave` | Ruta a su llave privada. |

El script [instalar_servidor.sh](agentes/instalar_servidor.sh) prepara una instancia local de laboratorio, genera el token y utiliza [generar_certificado.sh](agentes/generar_certificado.sh) para crear el certificado. La configuración inicial escucha únicamente en la interfaz local. El archivo operativo y las llaves se generan fuera del control de versiones.

Para preparar e iniciar una instancia de diagnóstico local:

```bash
cd agentes
bash instalar_servidor.sh s1
python3 Servidor.py
```

El certificado público generado (`agentes/certs/s1.crt`) se copia al directorio `orquestador/certs/` y el token generado se configura localmente en la entrada correspondiente del catálogo. La llave privada permanece únicamente en el agente.

El archivo [ssh-webservice.service](agentes/ssh-webservice.service) contiene una unidad opcional de systemd para ejecutar el agente como servicio de usuario.

---

## Funcionamiento del sistema

1. El usuario envía una consulta mediante Telegram.
2. El bot verifica que el chat esté autorizado y valida la operación solicitada.
3. El cliente consulta el catálogo e identifica el agente correspondiente.
4. El cliente establece una conexión TCP protegida con TLS y transmite una solicitud JSON.
5. El agente valida el token, el identificador y la operación; obtiene los datos solicitados del sistema.
6. El agente devuelve la respuesta al orquestador, que la presenta al usuario mediante Telegram.

El estado lógico de un agente determina si puede recibir consultas de diagnóstico. No representa necesariamente su estado de conectividad; el comando `check` permite comprobar si responde.

---

## Comandos del bot

| Comando | Descripción |
|---|---|
| `help` | Muestra las operaciones disponibles. |
| `listar` | Muestra los servidores registrados. |
| `listar-activos` | Muestra los servidores activos lógicamente. |
| `add sN` | Activa un servidor en el catálogo. |
| `remove sN` | Desactiva un servidor en el catálogo. |
| `check` | Consulta la disponibilidad de los servidores registrados. |
| `sN:hostname` | Consulta el nombre del equipo. |
| `sN:uptime` | Consulta el tiempo de actividad. |
| `sN:disk` | Consulta el espacio del disco raíz. |
| `sN:memory` | Consulta la memoria RAM. |
| `all:operacion` | Consulta una operación permitida en todos los agentes activos. |

El identificador `sN` corresponde al nombre de un agente registrado, como `s1` o `s2`.

---

## Protocolo de comunicación

La comunicación utiliza TCP sobre IPv4 con TLS 1.2 como versión mínima. Los mensajes se representan mediante objetos JSON codificados en UTF-8 y delimitados por un salto de línea (`\n`).

| Campo de la solicitud | Descripción |
|---|---|
| `servidor` | Identificador del agente. |
| `token` | Secreto compartido. |
| `tipo` | Tipo de solicitud: `ping` o `comando`. |
| `comando` | Nombre de una operación de diagnóstico permitida. |

El nombre `comando` se conserva como parte del formato original del protocolo; no representa una instrucción de shell. La respuesta contiene el resultado de la operación y los datos consultados.

---

## Tecnologías utilizadas

| Tecnología | Función |
|---|---|
| [Python](https://www.python.org/) | Implementación del orquestador y los agentes. |
| [Telegram Bot API](https://core.telegram.org/bots/api) | Interfaz de comunicación con el usuario. |
| [pyTelegramBotAPI](https://pytba.readthedocs.io/) | Biblioteca para gestionar el bot. |
| [Sockets](https://docs.python.org/3/library/socket.html) | Comunicación cliente-servidor mediante TCP. |
| [TLS](https://docs.python.org/3/library/ssl.html) | Protección de las conexiones. |
| JSON | Formato de intercambio y configuración. |
| Threading | Atención concurrente de solicitudes. |
| [OpenSSL](https://www.openssl.org/) | Generación de certificados. |
| Bash | Preparación de instancias locales. |
| systemd | Gestión opcional del servicio. |

---

## Autores

- Kevin Marzul Jeronimo Rojano | [kiraaab](https://github.com/kevinmaar)
- Juan Elias Antonio Ramirez | [western](https://github.com/western1258)
- Raul Nava Soler | [hoffman](https://github.com/Hoffman99)

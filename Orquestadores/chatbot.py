import telebot
import Cliente
import firewall
from ignore import TOKEN, CHATS_AUTORIZADOS

if not TOKEN or TOKEN == "TOKEN_DE_TU_BOT":
    raise SystemExit("Configura TOKEN en ignore.py")
if not CHATS_AUTORIZADOS or any(type(chat) is not int for chat in CHATS_AUTORIZADOS):
    raise SystemExit("Configura una lista de chats privados autorizados")

bot = telebot.TeleBot(TOKEN)


def no_autorizado(message):
    return message.chat.type != "private" or message.chat.id not in CHATS_AUTORIZADOS


def responder(message, texto):
    texto = texto or "NO HAY RESULTADOS"
    for i in range(0, len(texto), 4000):
        bot.reply_to(message, texto[i:i + 4000])


def help(message):
    responder(message, "listar | listar-activos | check | add sN | remove sN | help\n"
              "sN:hostname | sN:uptime | sN:disk | sN:memory\n"
              "all:operacion consulta todos los servidores activos")


def listar(message):
    activos = message.text == "listar-activos"
    respuesta = ""
    for r in Cliente.listar():
        if not activos or r["activo"]:
            respuesta += f"{r['servidor']} | {r['ip']} | {'Activo' if r['activo'] else 'Inactivo'}\n"
    responder(message, respuesta or "NO HAY SERVIDORES")


def mostrar(resultados):
    respuesta = ""
    for r in resultados:
        respuesta += f"[{r['servidor']}] {r['codigo']} {r['estado']}\n"
        if r["salida"]:
            respuesta += str(r["salida"]) + "\n"
        if r["error"]:
            respuesta += str(r["error"]) + "\n"
    return respuesta


def mensaje(message):
    if no_autorizado(message):
        return
    texto = message.text.strip()
    try:
        if texto in {"help", "/start", "/help"}:
            help(message)
        elif texto in {"listar", "listar-activos"}:
            listar(message)
        elif texto == "check":
            responder(message, mostrar(Cliente.cliente("check")))
        elif texto.startswith(("add ", "remove ")):
            partes = texto.split()
            if len(partes) != 2:
                raise ValueError("Formato: add sN o remove sN")
            responder(message, mostrar([Cliente.cambiar_estado(partes[1], partes[0] == "add")]))
        else:
            servidor, operacion = firewall.separar_solicitud(texto)
            responder(message, mostrar(Cliente.cliente(servidor, operacion)))
    except (ValueError, OSError, KeyError):
        responder(message, "SOLICITUD O CONFIGURACION INVALIDA")


if __name__ == "__main__":
    bot.register_message_handler(mensaje, content_types=["text"])
    bot.infinity_polling(skip_pending=True)

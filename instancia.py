"""Detecta duas cópias dos bots rodando ao mesmo tempo."""
import asyncio
import socket
import uuid
from datetime import datetime, timedelta, timezone

PORTA_LOCAL = 47653
INTERVALO = 30
TABELA = "command_cooldowns"


def travar_neste_computador(porta: int = PORTA_LOCAL):
    """Reserva uma porta local. Devolve None se outra cópia já a reservou."""
    trava = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        trava.bind(("127.0.0.1", porta))
        trava.listen(1)
    except OSError:
        trava.close()
        return None
    return trava


def _bater(client, eu: str, inicio: datetime) -> int:
    """Registra que esta cópia está viva e conta as outras que também estão."""
    agora = datetime.now(timezone.utc)
    client.table(TABELA).upsert(
        {"user_id": eu, "command": "heartbeat", "character": "rem",
         "last_used_at": agora.isoformat()},
        on_conflict="user_id,command,character").execute()
    # Só vale sinal dado depois que esta cópia subiu e há pouco tempo:
    # assim um simples reinício não gera alarme falso.
    limite = max(inicio + timedelta(seconds=INTERVALO),
                 agora - timedelta(seconds=INTERVALO * 2))
    result = (client.table(TABELA).select("user_id")
              .eq("command", "heartbeat")
              .gt("last_used_at", limite.isoformat()).execute())
    return sum(1 for row in (result.data or []) if row.get("user_id") != eu)


async def vigiar(client):
    eu = "_instancia_" + uuid.uuid4().hex[:8]
    inicio = datetime.now(timezone.utc)
    while True:
        try:
            outras = await asyncio.to_thread(_bater, client, eu, inicio)
            if outras:
                print(f"[INSTÂNCIA] ATENÇÃO: há {outras} outra(s) cópia(s) dos bots rodando "
                      "(outro PC ou hospedagem). Desligue uma para não duplicar mensagens.")
        except Exception as error:
            print(f"[INSTÂNCIA] Não foi possível verificar outras cópias: {type(error).__name__}")
        await asyncio.sleep(INTERVALO)

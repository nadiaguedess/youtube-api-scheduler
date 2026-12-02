"""Agendamento: próximos horários livres dentro dos slots configurados (ex.: ter/qui/dom 19h)."""
import glob
import json
import os
from datetime import datetime, timedelta, timezone

from . import Parar
from . import log as plog

DIAS = {"seg": 0, "ter": 1, "qua": 2, "qui": 3, "sex": 4, "sab": 5, "sáb": 5, "dom": 6}
NOMES_DIA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def obter_fuso(nome):
    """Fuso via zoneinfo (nunca um deslocamento fixo no código)."""
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    try:
        return ZoneInfo(nome)
    except ZoneInfoNotFoundError:
        raise Parar(
            f"fuso '{nome}' não encontrado pelo zoneinfo. No Windows o Python precisa do "
            "pacote 'tzdata' para isso: pip install tzdata"
        ) from None


def parse_slots(lista):
    slots = []
    for item in lista:
        try:
            dia, hora = item.split()
            h, m = hora.split(":")
            slots.append((DIAS[dia.lower()], int(h), int(m)))
        except (ValueError, KeyError):
            raise Parar(f"slot inválido: {item!r} (use o formato 'ter 19:00')") from None
    return slots


def para_utc_z(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def formatar_local(dt, tz):
    local = dt.astimezone(tz)
    return f"{NOMES_DIA[local.weekday()]} {local.strftime('%d/%m/%Y %H:%M')}"


def proximos_slots(agora, n, slots_cfg, tz, ocupados=(), margem_min=15):
    """Próximos n slots livres, contando de agora + margem, em ordem e sem repetir."""
    slots = parse_slots(slots_cfg)
    if not slots:
        raise Parar("nenhum slot configurado (veja 'slots' no config.toml)")
    limite = agora.astimezone(tz) + timedelta(minutes=margem_min)
    dia = limite.date()
    ocupados = set(ocupados)
    achados = []
    for _ in range(400):
        candidatos = sorted(
            datetime(dia.year, dia.month, dia.day, h, m, tzinfo=tz)
            for (wd, h, m) in slots if wd == dia.weekday()
        )
        for dt in candidatos:
            if dt >= limite and para_utc_z(dt) not in ocupados:
                achados.append(dt)
                if len(achados) == n:
                    return achados
        dia += timedelta(days=1)
    raise Parar("não achei slots livres suficientes")


def parse_explicito(texto, tz):
    try:
        ingenuo = datetime.strptime(texto, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise Parar(f"--agendar inválido: {texto!r} (use auto ou AAAA-MM-DDTHH:MM, no fuso configurado)") from None
    return ingenuo.replace(tzinfo=tz)


def parse_ocupados(texto, tz):
    """'2026-12-01T19:00,2026-12-03T19:00' (fuso configurado) -> conjunto de datas UTC 'Z'."""
    if not texto:
        return set()
    return {para_utc_z(parse_explicito(p.strip(), tz)) for p in texto.split(",") if p.strip()}


def fora_do_padrao(dt, slots_cfg, tz):
    local = dt.astimezone(tz)
    return (local.weekday(), local.hour, local.minute) not in parse_slots(slots_cfg)


def ler_agenda_json(caminho):
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8") as f:
        return json.load(f).get("agendados", [])


def gravar_agenda_json(caminho, publish_at_utc, video_id):
    """agenda.json local guarda só datas e ids."""
    itens = ler_agenda_json(caminho)
    itens.append({"publishAt_utc": publish_at_utc, "video_id": video_id})
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump({"agendados": itens}, f, ensure_ascii=False, indent=2)


def slots_ocupados(raiz_lotes, caminho_agenda):
    """Slots vistos nos publicacoes.log de todos os lotes e no agenda.json.

    Vídeos agendados por fora deste script NÃO são vistos (não consultamos a API).
    Use --ocupados para informá-los.
    """
    ocupados = set()
    for arq in glob.glob(os.path.join(raiz_lotes, "*", plog.NOME)):
        for reg in plog.ler(os.path.dirname(arq)):
            if reg.get("publishAt_utc"):
                ocupados.add(reg["publishAt_utc"])
    for item in ler_agenda_json(caminho_agenda):
        if item.get("publishAt_utc"):
            ocupados.add(item["publishAt_utc"])
    return ocupados

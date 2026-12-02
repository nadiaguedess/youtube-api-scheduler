"""publicacoes.log (JSONL na pasta do lote; gravado só no envio real)."""
import json
import os

NOME = "publicacoes.log"
CAMPOS = (
    "acao", "data_hora_local", "lote", "episodio", "canal_nome", "canal_id", "video_id", "link",
    "publishAt_utc", "publishAt_local", "privacidade", "capa", "capa_motivo", "legenda",
    "legenda_motivo", "mp4",
)


def ler(pasta_lote):
    caminho = os.path.join(pasta_lote, NOME)
    if not os.path.exists(caminho):
        return []
    regs = []
    with open(caminho, encoding="utf-8") as f:
        for linha in f:
            linha = linha.strip()
            if linha:
                try:
                    regs.append(json.loads(linha))
                except json.JSONDecodeError:
                    pass
    return regs


def enviado(pasta_lote, episodio):
    """Último registro de envio (com video_id) do episódio, ou None."""
    achado = None
    for reg in ler(pasta_lote):
        if reg.get("episodio") == episodio and reg.get("video_id"):
            achado = reg
    return achado


def gravar(pasta_lote, registro):
    """Grava uma linha. Só os campos conhecidos: nunca token, segredo ou cabeçalho HTTP."""
    linha = {c: registro.get(c) for c in CAMPOS}
    with open(os.path.join(pasta_lote, NOME), "a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return linha

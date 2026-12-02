"""Upload do vídeo, da capa e da legenda (plano B para canal sem verificação por telefone)."""
import random
import time

from . import validacao

RETRIAVEIS = {500, 502, 503, 504}
PARTES_INSERT = "snippet,status,paidProductPlacementDetails"
CHUNK = 8 * 1024 * 1024


def status_http(erro):
    resp = getattr(erro, "resp", None)
    status = getattr(resp, "status", None)
    try:
        return int(status) if status is not None else None
    except (TypeError, ValueError):
        return None


def midia_padrao(caminho, mimetype=None, resumable=True):
    from googleapiclient.http import MediaFileUpload
    if resumable:
        return MediaFileUpload(caminho, mimetype=mimetype or "video/*", chunksize=CHUNK, resumable=True)
    return MediaFileUpload(caminho, mimetype=mimetype)


def montar_corpo(ep, descricao_final, cfg, publish_at_utc=None):
    status = {
        "privacyStatus": "private",  # SEMPRE privado; nunca publico na hora
        "selfDeclaredMadeForKids": bool(cfg.feito_para_criancas),
        "containsSyntheticMedia": bool(cfg.conteudo_sintetico),
    }
    if publish_at_utc:
        status["publishAt"] = publish_at_utc
    return {
        "snippet": {
            "title": ep.titulo,
            "description": descricao_final,
            "tags": list(ep.tags),
            "categoryId": str(cfg.categoria_id),
            "defaultLanguage": cfg.idioma,
            "defaultAudioLanguage": cfg.idioma,
        },
        "status": status,
        "paidProductPlacementDetails": {"hasPaidProductPlacement": bool(cfg.product_placement_pago)},
    }


def enviar_video(youtube, ep, corpo, cfg, saida=print, fabrica_midia=None, dormir=time.sleep,
                 max_tentativas=10):
    """Upload resumível com espera exponencial. Devolve (video_id, tentativas_de_repeticao)."""
    assert corpo["status"]["privacyStatus"] == "private"
    fabrica_midia = fabrica_midia or midia_padrao
    midia = fabrica_midia(ep.mp4, mimetype="video/*", resumable=True)
    req = youtube.videos().insert(
        part=PARTES_INSERT, body=corpo, media_body=midia,
        notifySubscribers=bool(cfg.notificar_inscritos),
    )
    resposta = None
    tentativas = 0
    while resposta is None:
        try:
            progresso, resposta = req.next_chunk()
            if progresso is not None:
                saida(f"  enviando... {int(progresso.progress() * 100)}%")
        except Exception as erro:  # noqa: BLE001 - classificado abaixo
            codigo = status_http(erro)
            rede = codigo is None and isinstance(erro, (ConnectionError, TimeoutError, OSError))
            if codigo in RETRIAVEIS or rede:
                tentativas += 1
                if tentativas > max_tentativas:
                    raise
                espera = min(2 ** tentativas + random.random(), 64)
                saida(f"  falha temporária ({codigo or 'rede'}); "
                      f"tentativa {tentativas}/{max_tentativas} em {espera:.0f}s")
                dormir(espera)
                continue
            raise
    saida("  enviando... 100%")
    return resposta["id"], tentativas


def decidir_capa(capa_modo, sem_capa, tem_capa, long_uploads=None, simular=False):
    """Devolve (tentar, motivo)."""
    if not tem_capa:
        return False, "episódio sem capa.png/capa.jpg"
    if sem_capa:
        return False, "--sem-capa"
    if capa_modo == "nunca":
        return False, "capa_modo=nunca"
    if capa_modo == "sempre":
        return True, "capa_modo=sempre"
    if simular:
        return None, "depende do canal (auto)"
    if long_uploads == "allowed":
        return True, "auto: longUploadsStatus=allowed"
    return False, (
        f"auto: longUploadsStatus={long_uploads or 'ausente'}; o canal parece não estar verificado "
        "por telefone (se já verificou, use capa_modo=sempre)"
    )


def esperar_processamento(youtube, video_id, dormir=time.sleep, intervalo=15, limite=600, saida=print):
    """True quando processingStatus=succeeded; (False, motivo) em falha ou timeout."""
    for _ in range(max(1, limite // intervalo)):
        resp = youtube.videos().list(part="processingDetails", id=video_id).execute()
        itens = resp.get("items", []) or []
        st = itens[0].get("processingDetails", {}).get("processingStatus") if itens else None
        if st == "succeeded":
            return True, ""
        if st in ("failed", "terminated", "deleted", "rejected"):
            return False, f"processamento do vídeo terminou com status {st}"
        saida(f"  aguardando processamento do vídeo ({st or 'sem status'})...")
        dormir(intervalo)
    return False, f"processamento não terminou em {limite // 60} min (timeout)"


def aplicar_capa(youtube, video_id, capa, fabrica_midia=None):
    """Devolve (ok, motivo). Nunca levanta: falha de capa não derruba o envio."""
    fabrica_midia = fabrica_midia or midia_padrao
    try:
        midia = fabrica_midia(capa, mimetype=validacao.mime_capa(capa), resumable=False)
        youtube.thumbnails().set(videoId=video_id, media_body=midia).execute()
        return True, ""
    except Exception as erro:  # noqa: BLE001
        codigo = status_http(erro)
        if codigo == 403:
            return False, "thumbnails.set 403: canal sem permissão de capa personalizada (verificação por telefone?)"
        return False, f"thumbnails.set falhou ({codigo or type(erro).__name__})"


def enviar_legenda(youtube, video_id, legenda, idioma, nome, fabrica_midia=None):
    """Envia o .srt com captions.insert (400 unidades de cota). Devolve (ok, motivo).

    Nunca levanta: falha de legenda não derruba o envio do vídeo.
    """
    fabrica_midia = fabrica_midia or midia_padrao
    try:
        midia = fabrica_midia(legenda, mimetype="application/octet-stream", resumable=False)
        corpo = {"snippet": {"videoId": video_id, "language": idioma, "name": nome, "isDraft": False}}
        youtube.captions().insert(part="snippet", body=corpo, media_body=midia).execute()
        return True, ""
    except Exception as erro:  # noqa: BLE001
        codigo = status_http(erro)
        if codigo == 409:
            return False, "captions.insert 409: já existe legenda com este idioma e nome"
        if codigo == 403:
            return False, "captions.insert 403: permissão insuficiente (autorize de novo com --autorizar)"
        return False, f"captions.insert falhou ({codigo or type(erro).__name__})"


def aviso_legenda_pendente(lote, episodio, motivo):
    return (
        f"LEGENDA PENDENTE ({motivo}): o vídeo subiu sem legenda. "
        f'Corrija e rode --so-legenda --lote {lote} --episodio "{episodio}"'
    )


def aviso_capa_pendente(lote, episodio, motivo):
    return (
        f"CAPA PENDENTE ({motivo}): o canal parece não estar verificado por telefone. "
        "O vídeo subiu sem capa personalizada. Verifique em youtube.com/verify e depois rode "
        f'--so-capa --lote {lote} --episodio "{episodio}"'
    )


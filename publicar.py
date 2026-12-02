"""youtube-api-scheduler. Uso: python publicar.py --help

Envia Shorts (vídeo, capa e legenda .srt) pela YouTube Data API v3 e agenda a
publicação nos próximos horários livres. Tudo sobe PRIVADO (com ou sem
agendamento). Não existe opção para publicar como público na hora.
"""
import argparse
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from yt_scheduler import Parar, config  # noqa: E402
from yt_scheduler import agenda as mag  # noqa: E402
from yt_scheduler import canal as mcanal  # noqa: E402
from yt_scheduler import log as plog  # noqa: E402
from yt_scheduler import lote as mlote  # noqa: E402
from yt_scheduler import upload as mup  # noqa: E402
from yt_scheduler import validacao as val  # noqa: E402

PROIBIDAS = ("--publico", "--público", "--public", "--publicar", "--publish")
MSG_PUBLICO = (
    "RECUSADO: este script nunca publica como público na hora. Tudo sobe PRIVADO, com ou sem "
    "--agendar. Quem decide ir ao ar é você (pelo agendamento revisado ou no YouTube Studio)."
)


class Ctx:
    def __init__(self, entrada, saida, agora, fabrica_youtube, fabrica_midia, dormir,
                 flow_cls=None, keyring_mod=None, construir_youtube=None, automatico=False):
        self.entrada = entrada
        self.saida = saida
        self.agora = agora
        self.fabrica_youtube = fabrica_youtube
        self.fabrica_midia = fabrica_midia
        self.dormir = dormir
        self.flow_cls = flow_cls
        self.keyring_mod = keyring_mod
        self.construir_youtube = construir_youtube
        self.automatico = automatico


def montar_parser():
    p = argparse.ArgumentParser(
        prog="publicar.py",
        description="Envia e agenda Shorts pela YouTube Data API v3 (sempre privado até a hora agendada).",
    )
    p.add_argument("--autorizar", action="store_true", help="autoriza o canal (uma vez, no navegador)")
    p.add_argument("--revogar-local", action="store_true", help="apaga a autorização do cofre do sistema")
    p.add_argument("--lote", help="nome da pasta do lote (ex.: 2026-12-01)")
    p.add_argument("--episodio", help="nome da pasta do episódio dentro do lote")
    p.add_argument("--agendar", help="auto (próximos slots livres) ou AAAA-MM-DDTHH:MM (fuso do config)")
    p.add_argument("--ocupados", default="",
                   help="horários já usados por fora do script, separados por vírgula (AAAA-MM-DDTHH:MM)")
    p.add_argument("--simular", "--dry-run", dest="simular", action="store_true",
                   help="faz tudo sem credenciais, sem rede e sem gravar log")
    p.add_argument("--sem-capa", action="store_true", help="não aplica capa (plano B)")
    p.add_argument("--sem-legenda", action="store_true", help="não envia o .srt")
    p.add_argument("--so-capa", action="store_true",
                   help="aplica a capa num vídeo já enviado (usa o publicacoes.log)")
    p.add_argument("--so-legenda", action="store_true",
                   help="envia o .srt de um vídeo já enviado (usa o publicacoes.log)")
    p.add_argument("--reenviar", action="store_true", help="permite reenviar episódio já registrado no log")
    p.add_argument("--auto-confirmar", action="store_true",
                   help="para agendadores (cron/Task Scheduler): dispensa o CONFIRMO final; "
                        "avisos de formato, reenvio e canal não confirmado cancelam o envio")
    p.add_argument("--config", help="caminho do config.toml (padrão: o da pasta do projeto)")
    return p


def main(argv=None, entrada=input, saida=print, fabrica_youtube=None, agora=None,
         fabrica_midia=None, dormir=time.sleep, flow_cls=None, keyring_mod=None, construir_youtube=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    for a in argv:
        if a.lower().startswith(PROIBIDAS):
            saida(MSG_PUBLICO)
            return 2
    args = montar_parser().parse_args(argv)
    if fabrica_youtube is None:
        def fabrica_youtube():
            from yt_scheduler import auth
            return auth.youtube_do_cofre()
    ctx = Ctx(entrada, saida, agora or datetime.now(timezone.utc), fabrica_youtube, fabrica_midia,
              dormir, flow_cls, keyring_mod, construir_youtube, automatico=args.auto_confirmar)
    try:
        cfg = config.carregar(args.config)
        if args.autorizar:
            return cmd_autorizar(cfg, ctx)
        if args.revogar_local:
            return cmd_revogar(ctx)
        if not args.lote:
            raise Parar("informe --lote (e, se quiser um só, --episodio)")
        if args.so_capa:
            return cmd_so_extra(args, cfg, ctx, "capa")
        if args.so_legenda:
            return cmd_so_extra(args, cfg, ctx, "legenda")
        return cmd_enviar(args, cfg, ctx)
    except Parar as e:
        saida(f"ERRO: {e}")
        return 1


# ---------------------------------------------------------------- autorizar

def cmd_autorizar(cfg, ctx):
    from yt_scheduler import auth
    creds = auth.autorizar(ctx.saida, flow_cls=ctx.flow_cls, keyring_mod=ctx.keyring_mod)
    construir = ctx.construir_youtube or auth.construir_youtube
    info = mcanal.obter_canal(construir(creds))
    ctx.saida("Canal autorizado:")
    ctx.saida(f"  nome: {info['nome']}")
    ctx.saida(f"  id: {info['id']}")
    ctx.saida(f"  customUrl: {info['custom_url'] or '(sem)'}")
    ctx.saida(f"  longUploadsStatus: {info['long_uploads'] or '(ausente)'}")
    resp = ctx.entrada("Este é o canal que vai receber os vídeos? Digite CONFIRMO para gravar o id no config.toml: ")
    if resp.strip() != "CONFIRMO":
        auth.apagar_do_cofre(ctx.keyring_mod)
        ctx.saida("Não confirmado: a autorização foi apagada do cofre. Rode --autorizar de novo "
                  "e escolha o canal certo.")
        return 1
    config.gravar_canal_id(cfg.caminho, info["id"])
    ctx.saida(f"canal_esperado_id gravado no config.toml: {info['id']}")
    return 0


def cmd_revogar(ctx):
    from yt_scheduler import auth
    resp = ctx.entrada("Apagar a autorização do YouTube do cofre deste computador? Digite CONFIRMO: ")
    if resp.strip() != "CONFIRMO":
        ctx.saida("Cancelado: nada foi apagado.")
        return 1
    apagou = auth.apagar_do_cofre(ctx.keyring_mod)
    ctx.saida("Autorização apagada do cofre." if apagou else "Não havia autorização no cofre.")
    return 0


# ---------------------------------------------------------------- enviar

def _preparar(args, cfg, ctx):
    raiz = cfg.raiz_lotes
    nomes = mlote.listar_episodios(raiz, args.lote, args.episodio)
    pasta_lote = mlote.pasta_do_lote(raiz, args.lote)
    itens = []
    for nome in nomes:
        ep = mlote.carregar_episodio(raiz, args.lote, nome, cfg.padrao_video)
        it = {"ep": ep, "erros": list(ep.erros), "avisos": list(ep.avisos), "confirmar_formato": False,
              "reenvio": False, "quando": None}
        desc = val.adicionar_shorts(ep.descricao, cfg.incluir_hashtag_shorts) if ep.descricao else ""
        it["descricao"] = desc
        if ep.titulo:
            it["erros"] += val.validar_titulo(ep.titulo)
        if ep.descricao:
            it["erros"] += val.validar_descricao(desc, cfg.site_obrigatorio)
        if ep.tags:
            it["erros"] += val.validar_tags(ep.tags)
        e, a = val.validar_capa(ep.capa, cfg.capa_max_mb)
        it["erros"] += e
        it["avisos"] += a
        if ep.legenda:
            it["erros"] += val.validar_legenda(ep.legenda)
        if ep.mp4:
            it["video"] = val.ler_mp4(ep.mp4)
            av, conf = val.avaliar_video(it["video"], cfg.max_duracao_s)
            it["avisos"] += av
            it["confirmar_formato"] = conf
        reg = plog.enviado(pasta_lote, ep.nome)
        if reg:
            if args.reenviar:
                it["reenvio"] = True
                it["avisos"].append(f"já enviado antes (video_id {reg.get('video_id')}): REENVIO pedido")
            else:
                it["erros"].append(f"já enviado (video_id {reg.get('video_id')}); para reenviar use --reenviar")
        itens.append(it)

    tz = None
    if args.agendar:
        tz = mag.obter_fuso(cfg.fuso)
        ocupados = mag.slots_ocupados(raiz, cfg.caminho_agenda) | mag.parse_ocupados(args.ocupados, tz)
        if args.agendar.lower() == "auto":
            # No auto a margem é maior (margem_auto_horas): dá tempo de revisar no Studio
            # e evita publicar "hoje daqui a pouco".
            margem = max(cfg.margem_min, cfg.margem_auto_horas * 60)
            datas = mag.proximos_slots(ctx.agora, len(itens), cfg.slots, tz, ocupados, margem)
            if args.simular and args.episodio:
                ctx.saida("AVISO: com --episodio, os outros episódios do lote não ficam reservados nesta "
                          "simulação. Para ver a distribuição do lote, simule sem --episodio.")
        else:
            if len(itens) != 1:
                raise Parar("--agendar com horário explícito vale só para UM episódio (use --episodio)")
            dt = mag.parse_explicito(args.agendar, tz)
            if mag.fora_do_padrao(dt, cfg.slots, tz):
                itens[0]["avisos"].append("horário fora dos slots configurados")
            if mag.para_utc_z(dt) in ocupados:
                itens[0]["avisos"].append("já existe vídeo agendado neste horário")
            datas = [dt]
        for it, dt in zip(itens, datas, strict=True):
            it["quando"] = dt
            it["erros"] += val.validar_publish_at(dt.astimezone(timezone.utc), ctx.agora, cfg.margem_min)
    return pasta_lote, itens, tz


def _imprimir_tabela(itens, canal_txt, tz, saida):
    saida("")
    saida("=" * 72)
    saida(f"CONFERÊNCIA ANTES DO ENVIO  |  canal: {canal_txt}")
    saida("=" * 72)
    for i, it in enumerate(itens, 1):
        ep = it["ep"]
        saida(f"[{i}] episódio: {ep.nome}   ({os.path.basename(ep.mp4) if ep.mp4 else 'sem mp4'})")
        saida(f"    título ({len(ep.titulo)} car.): {ep.titulo}")
        d = it["descricao"]
        saida(f"    descrição: {len(d.encode('utf-8'))} bytes; #Shorts: {'sim' if '#shorts' in d.lower() else 'não'}")
        saida(f"    descrição (200 primeiros car.): {d[:200]!r}")
        saida(f"    tags: {len(ep.tags)} tags, {val.tamanho_tags(ep.tags)}/500 car.")
        v = it.get("video")
        if v:
            saida(f"    vídeo: {v[0]:.1f} s, {v[1]}x{v[2]}")
        if it["quando"]:
            saida(f"    horário: {mag.formatar_local(it['quando'], tz)}  |  UTC: {mag.para_utc_z(it['quando'])}")
        else:
            saida("    agendamento: nenhum (sobe PRIVADO sem data)")
        saida(f"    capa: {it['capa_txt']}")
        saida(f"    legenda: {it['legenda_txt']}")
        for a in it["avisos"]:
            saida(f"    AVISO: {a}")
    saida("=" * 72)


def _capa_txt(tentar, motivo):
    if tentar is None:
        return motivo
    return f"vai ({motivo})" if tentar else f"pendente ({motivo})"


def _legenda_txt(ep, cfg, sem_legenda):
    if not ep.legenda:
        return "nenhuma (sem arquivo .srt)"
    if sem_legenda or cfg.legenda_modo == "nunca":
        return "não será enviada (--sem-legenda ou legenda_modo=nunca)"
    return f"vai ({os.path.basename(ep.legenda)}, idioma {cfg.idioma})"


def _enviar_legenda_ok(ep, cfg, sem_legenda):
    return bool(ep.legenda) and not sem_legenda and cfg.legenda_modo != "nunca"


def cmd_enviar(args, cfg, ctx):
    saida = ctx.saida
    pasta_lote, itens, tz = _preparar(args, cfg, ctx)

    com_erro = [it for it in itens if it["erros"]]
    if com_erro:
        for it in com_erro:
            saida(f"[{it['ep'].nome}]")
            for e in it["erros"]:
                saida(f"  ERRO: {e}")
        raise Parar("validação falhou: nada foi enviado")

    for it in itens:
        it["legenda_txt"] = _legenda_txt(it["ep"], cfg, args.sem_legenda)
    n_leg = sum(1 for it in itens if _enviar_legenda_ok(it["ep"], cfg, args.sem_legenda))

    if args.simular:
        for it in itens:
            t, m = mup.decidir_capa(cfg.capa_modo, args.sem_capa, bool(it["ep"].capa), simular=True)
            it["tentar_capa"], it["capa_txt"] = t, _capa_txt(t, m)
        _imprimir_tabela(itens, f"{cfg.canal_esperado_nome or '(canal a conferir)'} (será conferido no envio real)",
                         tz, saida)
        if any(it["confirmar_formato"] for it in itens):
            saida("No envio real será pedida uma confirmação À PARTE por causa do aviso de formato/duração.")
        saida("Conferência do canal (channels.list mine=true): será feita no envio real.")
        saida(f"Conferência da categoria {cfg.categoria_id} (videoCategories.list {cfg.regiao}): "
              "será feita no envio real.")
        n = len(itens)
        n_capa = sum(1 for it in itens if it["tentar_capa"] is not False)
        saida(
            f"Cota estimada: {n} upload(s) do balde 'Video Uploads' (100 por dia) + "
            f"≈{50 * n_capa} unidades de capa (thumbnails.set ≈50 cada, {n_capa} possível(is)) + "
            f"≈{400 * n_leg} unidades de legenda (captions.insert ≈400 cada, {n_leg} arquivo(s)) + "
            f"≈2 unidades de consultas (channels.list e videoCategories.list, ≈1 cada) + "
            f"≈1 unidade por consulta de processamento (videos.list a cada 15 s, até 40 por capa). "
            "Total do balde geral: 10.000 unidades/dia."
        )
        saida("SIMULAÇÃO: nada foi enviado.")
        return 0

    # ---- modo real
    tz = tz or mag.obter_fuso(cfg.fuso)
    youtube = ctx.fabrica_youtube()
    info = mcanal.conferir_canal(youtube, cfg, ctx.entrada, saida, automatico=ctx.automatico)
    titulo_cat = mcanal.conferir_categoria(youtube, cfg.categoria_id, cfg.regiao)
    saida(f"Categoria {cfg.categoria_id}: {titulo_cat}")
    for it in itens:
        t, m = mup.decidir_capa(cfg.capa_modo, args.sem_capa, bool(it["ep"].capa), info["long_uploads"])
        it["tentar_capa"], it["motivo_capa"], it["capa_txt"] = t, m, _capa_txt(t, m)
    _imprimir_tabela(itens, f"{info['nome']} ({info['id']})", tz, saida)

    if any(it["confirmar_formato"] for it in itens):
        if ctx.automatico:
            raise Parar("vídeo horizontal ou acima do limite de duração: confirmação manual necessária")
        r = ctx.entrada("!!! Há vídeo horizontal ou acima do limite de duração (veja os AVISOS). "
                        "Para enviar mesmo assim, digite CONFIRMO: ")
        if r.strip() != "CONFIRMO":
            saida("Cancelado: nada foi enviado.")
            return 1
    if any(it["reenvio"] for it in itens):
        if ctx.automatico:
            raise Parar("reenvio de episódio já publicado: confirmação manual necessária")
        r = ctx.entrada("Há REENVIO de episódio já publicado. Para reenviar, digite CONFIRMO: ")
        if r.strip() != "CONFIRMO":
            saida("Cancelado: nada foi enviado.")
            return 1
    if not ctx.automatico:
        r = ctx.entrada("Tudo sobe PRIVADO. Digite CONFIRMO para enviar (qualquer outra resposta cancela): ")
        if r.strip() != "CONFIRMO":
            saida("Cancelado: nada foi enviado.")
            return 1

    for it in itens:
        ep = it["ep"]
        utc_z = mag.para_utc_z(it["quando"]) if it["quando"] else None
        corpo = mup.montar_corpo(ep, it["descricao"], cfg, utc_z)
        saida(f"Enviando {ep.nome}...")
        vid, tent = mup.enviar_video(youtube, ep, corpo, cfg, saida, ctx.fabrica_midia, ctx.dormir)
        link = f"https://youtu.be/{vid}"
        capa_ok, motivo = False, it["motivo_capa"]
        if it["tentar_capa"]:
            capa_ok, motivo = mup.esperar_processamento(youtube, vid, ctx.dormir, saida=saida)
            if capa_ok:
                capa_ok, motivo = mup.aplicar_capa(youtube, vid, ep.capa, ctx.fabrica_midia)
        leg_status, leg_motivo = "nenhuma", ""
        if _enviar_legenda_ok(ep, cfg, args.sem_legenda):
            leg_ok, leg_motivo = mup.enviar_legenda(youtube, vid, ep.legenda, cfg.idioma, cfg.legenda_nome,
                                                    ctx.fabrica_midia)
            leg_status = "enviada" if leg_ok else "pendente"
        plog.gravar(pasta_lote, {
            "acao": "envio",
            "data_hora_local": datetime.now(timezone.utc).astimezone(tz).strftime("%Y-%m-%d %H:%M:%S"),
            "lote": ep.lote, "episodio": ep.nome, "canal_nome": info["nome"], "canal_id": info["id"],
            "video_id": vid, "link": link, "publishAt_utc": utc_z,
            "publishAt_local": mag.formatar_local(it["quando"], tz) if it["quando"] else None,
            "privacidade": "private", "capa": "aplicada" if capa_ok else "pendente",
            "capa_motivo": "" if capa_ok else motivo,
            "legenda": leg_status, "legenda_motivo": leg_motivo,
            "mp4": os.path.basename(ep.mp4),
        })
        if utc_z:
            mag.gravar_agenda_json(cfg.caminho_agenda, utc_z, vid)
        saida("-" * 72)
        saida(f"OK: {link}")
        if utc_z:
            saida(f"  status: agendado para {mag.formatar_local(it['quando'], tz)} ({cfg.fuso})")
        else:
            saida("  status: privado (sem data)")
        saida(f"  canal: {info['nome']} ({info['id']})")
        if tent:
            saida(f"  repetições do upload: {tent}")
        if capa_ok:
            saida("  capa: aplicada")
        else:
            saida(f"  capa: pendente ({motivo})")
            saida("  " + mup.aviso_capa_pendente(ep.lote, ep.nome, motivo))
        if leg_status == "enviada":
            saida("  legenda: enviada")
        elif leg_status == "pendente":
            saida(f"  legenda: pendente ({leg_motivo})")
            saida("  " + mup.aviso_legenda_pendente(ep.lote, ep.nome, leg_motivo))
    return 0


# ---------------------------------------------------------------- só capa / só legenda

def cmd_so_extra(args, cfg, ctx, tipo):
    """Aplica só a capa ou só a legenda num vídeo já enviado (tipo: 'capa' ou 'legenda')."""
    if not args.episodio:
        raise Parar(f"--so-{tipo} exige --episodio")
    raiz = cfg.raiz_lotes
    pasta_lote = mlote.pasta_do_lote(raiz, args.lote)
    reg = plog.enviado(pasta_lote, args.episodio)
    if not reg:
        raise Parar("não achei o video_id deste episódio no publicacoes.log")
    ep = mlote.carregar_episodio(raiz, args.lote, args.episodio, cfg.padrao_video)
    arquivo = ep.capa if tipo == "capa" else ep.legenda
    if not arquivo:
        raise Parar("o episódio não tem capa.png nem capa.jpg" if tipo == "capa"
                    else "o episódio não tem arquivo .srt")
    erros = val.validar_capa(arquivo, cfg.capa_max_mb)[0] if tipo == "capa" else val.validar_legenda(arquivo)
    if erros:
        raise Parar("; ".join(erros))
    vid = reg["video_id"]
    if args.simular:
        ctx.saida(f"SIMULAÇÃO: aplicaria {os.path.basename(arquivo)} em https://youtu.be/{vid}. Nada foi enviado.")
        return 0
    tz = mag.obter_fuso(cfg.fuso)
    youtube = ctx.fabrica_youtube()
    info = mcanal.conferir_canal(youtube, cfg, ctx.entrada, ctx.saida, automatico=ctx.automatico)
    if not ctx.automatico:
        r = ctx.entrada(f"Aplicar {os.path.basename(arquivo)} em https://youtu.be/{vid}? Digite CONFIRMO: ")
        if r.strip() != "CONFIRMO":
            ctx.saida("Cancelado: nada foi enviado.")
            return 1
    if tipo == "capa":
        ok, motivo = mup.esperar_processamento(youtube, vid, ctx.dormir, saida=ctx.saida)
        if ok:
            ok, motivo = mup.aplicar_capa(youtube, vid, arquivo, ctx.fabrica_midia)
    else:
        ok, motivo = mup.enviar_legenda(youtube, vid, arquivo, cfg.idioma, cfg.legenda_nome, ctx.fabrica_midia)
    registro = {
        "acao": f"so-{tipo}",
        "data_hora_local": datetime.now(timezone.utc).astimezone(tz).strftime("%Y-%m-%d %H:%M:%S"),
        "lote": ep.lote, "episodio": ep.nome, "canal_nome": info["nome"], "canal_id": info["id"],
        "video_id": vid, "link": f"https://youtu.be/{vid}", "publishAt_utc": reg.get("publishAt_utc"),
        "publishAt_local": reg.get("publishAt_local"), "privacidade": reg.get("privacidade"),
        "capa": reg.get("capa"), "capa_motivo": reg.get("capa_motivo"),
        "legenda": reg.get("legenda"), "legenda_motivo": reg.get("legenda_motivo"),
        "mp4": reg.get("mp4"),
    }
    registro[tipo] = "aplicada" if tipo == "capa" and ok else ("enviada" if ok else "pendente")
    registro[f"{tipo}_motivo"] = "" if ok else motivo
    plog.gravar(pasta_lote, registro)
    if ok:
        ctx.saida(f"{tipo.capitalize()} {'aplicada' if tipo == 'capa' else 'enviada'} em https://youtu.be/{vid}")
    elif tipo == "capa":
        ctx.saida(mup.aviso_capa_pendente(ep.lote, ep.nome, motivo))
    else:
        ctx.saida(mup.aviso_legenda_pendente(ep.lote, ep.nome, motivo))
    return 0


if __name__ == "__main__":
    for _fluxo in (sys.stdout, sys.stderr):
        try:
            _fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    config.carregar_dotenv()
    sys.exit(main())

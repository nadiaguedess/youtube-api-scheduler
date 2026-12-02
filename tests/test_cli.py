import json
import os

from tests import util
from tests.util import CofreFalso, FlowFalso, YouTubeFalso, criar_episodio, escrever_config, rodar
from yt_scheduler import config


def base(projeto):
    return ["--config", projeto["config"]]


def nenhum_log(projeto):
    return not os.path.exists(os.path.join(projeto["lotes"], "lote1", "publicacoes.log"))


def test_recusa_publicar_publico(projeto):
    codigo, saida = rodar(["--publico"])
    assert codigo == 2 and "RECUSADO" in saida


def test_exige_lote(projeto):
    codigo, saida = rodar(base(projeto))
    assert codigo == 1 and "--lote" in saida


def test_simular_nao_grava_nem_chama_api(projeto):
    criar_episodio(projeto["lotes"])
    codigo, saida = rodar(base(projeto) + ["--simular", "--lote", "lote1", "--agendar", "auto"],
                          fabrica_youtube=lambda: (_ for _ in ()).throw(AssertionError("não deveria chamar API")))
    assert codigo == 0
    assert "SIMULAÇÃO: nada foi enviado." in saida
    assert "legenda: vai (legenda.srt" in saida
    assert nenhum_log(projeto)
    assert not os.path.exists(os.path.join(projeto["tmp"], "agenda.json"))


def test_dry_run_e_alias_de_simular(projeto):
    criar_episodio(projeto["lotes"])
    codigo, saida = rodar(base(projeto) + ["--dry-run", "--lote", "lote1"])
    assert codigo == 0 and "SIMULAÇÃO" in saida


def test_auto_usa_margem_de_24h(projeto):
    criar_episodio(projeto["lotes"], nome="ep1")
    criar_episodio(projeto["lotes"], nome="ep2")
    # terça 16:00 local: o slot de hoje 19:00 NÃO pode ser usado (margem de 24h)
    codigo, saida = rodar(base(projeto) + ["--simular", "--lote", "lote1", "--agendar", "auto"],
                          agora=util.agora_fixo(hora=19))
    assert codigo == 0
    assert "quinta 03/12/2026 19:00" in saida and "domingo 06/12/2026 19:00" in saida
    assert "terça 01/12/2026 19:00" not in saida


def test_simular_episodio_com_auto_avisa(projeto):
    criar_episodio(projeto["lotes"])
    _, saida = rodar(base(projeto) + ["--simular", "--lote", "lote1", "--episodio", "ep1", "--agendar", "auto"])
    assert "não ficam reservados" in saida


def test_ocupados_externos(projeto):
    criar_episodio(projeto["lotes"])
    _, saida = rodar(base(projeto) + ["--simular", "--lote", "lote1", "--agendar", "auto",
                                      "--ocupados", "2026-12-03T19:00"])
    assert "quinta 03/12/2026 19:00" not in saida and "domingo 06/12/2026 19:00" in saida


def test_horario_explicito_no_passado_bloqueia(projeto):
    criar_episodio(projeto["lotes"])
    codigo, saida = rodar(base(projeto) + ["--simular", "--lote", "lote1", "--episodio", "ep1",
                                           "--agendar", "2026-11-30T19:00"])
    assert codigo == 1 and "publishAt no passado" in saida


def test_explicito_exige_um_episodio(projeto):
    criar_episodio(projeto["lotes"], nome="ep1")
    criar_episodio(projeto["lotes"], nome="ep2")
    codigo, saida = rodar(base(projeto) + ["--simular", "--lote", "lote1", "--agendar", "2026-12-08T19:00"])
    assert codigo == 1 and "UM episódio" in saida


def test_validacao_bloqueia(projeto):
    criar_episodio(projeto["lotes"], mp4=False)
    codigo, saida = rodar(base(projeto) + ["--simular", "--lote", "lote1"])
    assert codigo == 1 and "nenhum arquivo *.mp4" in saida


def test_site_obrigatorio_configuravel(projeto):
    criar_episodio(projeto["lotes"])
    cfg = escrever_config(str(projeto["tmp"]), projeto["lotes"], 'site_obrigatorio = "meusite.com"')
    codigo, saida = rodar(["--config", cfg, "--simular", "--lote", "lote1"])
    assert codigo == 1 and "meusite.com" in saida


def test_envio_real_completo(projeto):
    criar_episodio(projeto["lotes"])
    yt = YouTubeFalso()
    codigo, saida = rodar(base(projeto) + ["--lote", "lote1", "--agendar", "auto"], entradas=["CONFIRMO", "CONFIRMO"],
                          fabrica_youtube=lambda: yt, fabrica_midia=util.midia_falsa)
    assert codigo == 0, saida
    assert yt.nomes().count("videos.insert") == 1
    assert "thumbnails.set" in yt.nomes() and "captions.insert" in yt.nomes()
    insert = next(kw for n, kw in yt.chamadas if n == "videos.insert")
    assert insert["body"]["status"]["privacyStatus"] == "private"
    assert insert["body"]["status"]["publishAt"] == "2026-12-03T22:00:00Z"  # terça 09h local + 24h -> quinta 19h
    legenda = next(kw for n, kw in yt.chamadas if n == "captions.insert")
    assert legenda["body"]["snippet"]["videoId"] == "vid123"
    assert legenda["body"]["snippet"]["language"] == "pt-BR"
    registro = json.loads(open(os.path.join(projeto["lotes"], "lote1", "publicacoes.log"), encoding="utf-8").readline())
    assert registro["legenda"] == "enviada" and registro["capa"] == "aplicada"
    assert registro["privacidade"] == "private"
    agenda = json.load(open(os.path.join(projeto["tmp"], "agenda.json"), encoding="utf-8"))
    assert agenda["agendados"][0]["video_id"] == "vid123"


def test_segundo_envio_nao_repete_horario(projeto):
    criar_episodio(projeto["lotes"], nome="ep1")
    criar_episodio(projeto["lotes"], nome="ep2")
    agora = util.agora_fixo(hora=19)  # terça 16:00 local -> primeiro slot livre é quinta 19:00
    codigo, _ = rodar(base(projeto) + ["--lote", "lote1", "--episodio", "ep1", "--agendar", "auto", "--sem-legenda"],
                      entradas=["CONFIRMO", "CONFIRMO"], fabrica_youtube=lambda: YouTubeFalso(),
                      fabrica_midia=util.midia_falsa, agora=agora)
    assert codigo == 0
    agenda = json.load(open(os.path.join(projeto["tmp"], "agenda.json"), encoding="utf-8"))["agendados"]
    assert [a["publishAt_utc"] for a in agenda] == ["2026-12-03T22:00:00Z"]
    _, saida = rodar(base(projeto) + ["--simular", "--lote", "lote1", "--episodio", "ep2", "--agendar", "auto"],
                     agora=agora)
    assert "domingo 06/12/2026 19:00" in saida and "quinta 03/12/2026 19:00" not in saida


def test_cancelar_nao_envia(projeto):
    criar_episodio(projeto["lotes"])
    yt = YouTubeFalso()
    codigo, saida = rodar(base(projeto) + ["--lote", "lote1"], entradas=["CONFIRMO", "nao"],
                          fabrica_youtube=lambda: yt, fabrica_midia=util.midia_falsa)
    assert codigo == 1 and "Cancelado" in saida
    assert "videos.insert" not in yt.nomes()


def test_canal_errado_para(projeto):
    criar_episodio(projeto["lotes"])
    cfg = escrever_config(str(projeto["tmp"]), projeto["lotes"], 'canal_esperado_id = "OUTRO"')
    yt = YouTubeFalso()
    codigo, saida = rodar(["--config", cfg, "--lote", "lote1"], fabrica_youtube=lambda: yt,
                          fabrica_midia=util.midia_falsa)
    assert codigo == 1 and "não é o esperado" in saida
    assert "videos.insert" not in yt.nomes()


def test_falha_de_legenda_nao_derruba_envio(projeto):
    criar_episodio(projeto["lotes"])

    class Erro(Exception):
        class resp:  # noqa: N801
            status = 409
    yt = YouTubeFalso(erro_legenda=Erro())
    codigo, saida = rodar(base(projeto) + ["--lote", "lote1"], entradas=["CONFIRMO", "CONFIRMO"],
                          fabrica_youtube=lambda: yt, fabrica_midia=util.midia_falsa)
    assert codigo == 0 and "LEGENDA PENDENTE" in saida and "409" in saida
    registro = json.loads(open(os.path.join(projeto["lotes"], "lote1", "publicacoes.log"), encoding="utf-8").readline())
    assert registro["legenda"] == "pendente"


def test_sem_legenda_e_legenda_modo_nunca(projeto):
    criar_episodio(projeto["lotes"])
    yt = YouTubeFalso()
    rodar(base(projeto) + ["--lote", "lote1", "--sem-legenda"], entradas=["CONFIRMO", "CONFIRMO"],
          fabrica_youtube=lambda: yt, fabrica_midia=util.midia_falsa)
    assert "captions.insert" not in yt.nomes()


def test_so_legenda_e_so_capa(projeto):
    criar_episodio(projeto["lotes"])
    yt = YouTubeFalso()
    rodar(base(projeto) + ["--lote", "lote1", "--sem-legenda", "--sem-capa"], entradas=["CONFIRMO", "CONFIRMO"],
          fabrica_youtube=lambda: yt, fabrica_midia=util.midia_falsa)
    yt2 = YouTubeFalso()
    codigo, saida = rodar(base(projeto) + ["--so-legenda", "--lote", "lote1", "--episodio", "ep1"],
                          entradas=["CONFIRMO", "CONFIRMO"], fabrica_youtube=lambda: yt2,
                          fabrica_midia=util.midia_falsa)
    assert codigo == 0 and "Legenda enviada" in saida and yt2.nomes().count("captions.insert") == 1
    codigo, saida = rodar(base(projeto) + ["--so-capa", "--lote", "lote1", "--episodio", "ep1"],
                          entradas=["CONFIRMO", "CONFIRMO"], fabrica_youtube=lambda: yt2,
                          fabrica_midia=util.midia_falsa)
    assert codigo == 0 and "Capa aplicada" in saida
    codigo, saida = rodar(base(projeto) + ["--so-legenda", "--simular", "--lote", "lote1", "--episodio", "ep1"])
    assert codigo == 0 and "SIMULAÇÃO" in saida


def test_auto_confirmar_exige_canal_id(projeto):
    criar_episodio(projeto["lotes"])
    yt = YouTubeFalso()
    codigo, saida = rodar(base(projeto) + ["--lote", "lote1", "--auto-confirmar"], fabrica_youtube=lambda: yt,
                          fabrica_midia=util.midia_falsa)
    assert codigo == 1 and "canal_esperado_id" in saida and "videos.insert" not in yt.nomes()


def test_auto_confirmar_envia_sem_perguntar(projeto):
    criar_episodio(projeto["lotes"])
    cfg = escrever_config(str(projeto["tmp"]), projeto["lotes"], 'canal_esperado_id = "CANAL_TESTE"')
    yt = YouTubeFalso()
    codigo, saida = rodar(["--config", cfg, "--lote", "lote1", "--auto-confirmar"], fabrica_youtube=lambda: yt,
                          fabrica_midia=util.midia_falsa)  # sem entradas: qualquer input() falharia
    assert codigo == 0, saida
    assert yt.nomes().count("videos.insert") == 1


def test_auto_confirmar_nao_aceita_video_horizontal(projeto):
    criar_episodio(projeto["lotes"], largura=1920, altura=1080)
    cfg = escrever_config(str(projeto["tmp"]), projeto["lotes"], 'canal_esperado_id = "CANAL_TESTE"')
    yt = YouTubeFalso()
    codigo, saida = rodar(["--config", cfg, "--lote", "lote1", "--auto-confirmar"], fabrica_youtube=lambda: yt,
                          fabrica_midia=util.midia_falsa)
    assert codigo == 1 and "confirmação manual" in saida and "videos.insert" not in yt.nomes()


def test_reenvio_bloqueado_sem_flag(projeto):
    criar_episodio(projeto["lotes"])
    with open(os.path.join(projeto["lotes"], "lote1", "publicacoes.log"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"episodio": "ep1", "video_id": "antigo"}) + "\n")
    codigo, saida = rodar(base(projeto) + ["--simular", "--lote", "lote1"])
    assert codigo == 1 and "já enviado" in saida


def test_autorizar_grava_so_refresh_token_no_cofre(projeto, monkeypatch, tmp_path):
    segredo = tmp_path / "client_secret.json"
    segredo.write_text("{}")
    monkeypatch.setenv("YT_SCHEDULER_CLIENT_SECRET", str(segredo))
    cofre = CofreFalso()
    yt = YouTubeFalso()
    codigo, saida = rodar(base(projeto) + ["--autorizar"], entradas=["CONFIRMO"], flow_cls=FlowFalso, keyring_mod=cofre,
                          construir_youtube=lambda creds: yt)
    assert codigo == 0, saida
    assert cofre.dados == {("youtube-api-scheduler", "canal"): "REFRESH_TOKEN_FALSO"}
    assert "REFRESH_TOKEN_FALSO" not in saida
    assert set(FlowFalso.escopos) == {"https://www.googleapis.com/auth/youtube.upload",
                                      "https://www.googleapis.com/auth/youtube.force-ssl"}
    assert 'canal_esperado_id = "CANAL_TESTE"' in open(projeto["config"], encoding="utf-8").read()


def test_autorizar_nao_confirmado_apaga_cofre(projeto, monkeypatch, tmp_path):
    segredo = tmp_path / "client_secret.json"
    segredo.write_text("{}")
    monkeypatch.setenv("YT_SCHEDULER_CLIENT_SECRET", str(segredo))
    cofre = CofreFalso()
    codigo, _ = rodar(base(projeto) + ["--autorizar"], entradas=["nao"], flow_cls=FlowFalso, keyring_mod=cofre,
                      construir_youtube=lambda creds: YouTubeFalso())
    assert codigo == 1 and cofre.dados == {}


def test_autorizar_sem_client_secret(projeto):
    codigo, saida = rodar(base(projeto) + ["--autorizar"], flow_cls=FlowFalso, keyring_mod=CofreFalso())
    assert codigo == 1 and "YT_SCHEDULER_CLIENT_SECRET" in saida


def test_revogar_local(projeto):
    cofre = CofreFalso()
    cofre.set_password("youtube-api-scheduler", "canal", "x")
    codigo, saida = rodar(base(projeto) + ["--revogar-local"], entradas=["CONFIRMO"], keyring_mod=cofre)
    assert codigo == 0 and cofre.dados == {} and "apagada" in saida
    codigo, _ = rodar(base(projeto) + ["--revogar-local"], entradas=["nao"], keyring_mod=cofre)
    assert codigo == 1


def test_config_env_e_dotenv(monkeypatch, tmp_path):
    monkeypatch.setenv("YT_SCHEDULER_LOTES", str(tmp_path / "meus-lotes"))
    cfg = config.carregar(str(tmp_path / "nao-existe.toml"))
    assert cfg.raiz_lotes == str(tmp_path / "meus-lotes")
    monkeypatch.delenv("YT_SCHEDULER_LOTES")
    env = tmp_path / ".env"
    env.write_text('# comentário\nYT_SCHEDULER_LOTES="/tmp/x"\nYT_SCHEDULER_KEYRING_SERVICE=outro\n', encoding="utf-8")
    config.carregar_dotenv(str(env))
    assert os.environ["YT_SCHEDULER_LOTES"] == "/tmp/x"
    assert config.servico_cofre() == "outro"
    monkeypatch.delenv("YT_SCHEDULER_LOTES")
    monkeypatch.delenv("YT_SCHEDULER_KEYRING_SERVICE")


def test_config_invalida(tmp_path):
    import pytest

    from yt_scheduler import Parar
    cfg = tmp_path / "c.toml"
    cfg.write_text('capa_modo = "xis"\n', encoding="utf-8")
    with pytest.raises(Parar):
        config.carregar(str(cfg))
    cfg.write_text('legenda_modo = "xis"\n', encoding="utf-8")
    with pytest.raises(Parar):
        config.carregar(str(cfg))


def test_gravar_canal_id_valida_formato(tmp_path):
    import pytest

    from yt_scheduler import Parar
    cfg = tmp_path / "c.toml"
    with pytest.raises(Parar):
        config.gravar_canal_id(str(cfg), 'x"; rm -rf')
    config.gravar_canal_id(str(cfg), "UC_abc-123")
    config.gravar_canal_id(str(cfg), "UC_novo")
    assert cfg.read_text(encoding="utf-8").count("canal_esperado_id") == 1

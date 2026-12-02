import os

from tests import util
from yt_scheduler import validacao as val


def test_adicionar_shorts():
    assert val.adicionar_shorts("texto") == "texto\n\n#Shorts"
    assert val.adicionar_shorts("texto\n#a #b") == "texto\n#a #b #Shorts"
    assert val.adicionar_shorts("já tem #shorts") == "já tem #shorts"
    assert val.adicionar_shorts("texto", ativo=False) == "texto"


def test_titulo_e_descricao():
    assert val.validar_titulo("ok") == []
    assert val.validar_titulo("x" * 101)
    assert val.validar_titulo("a <b>")
    assert val.validar_descricao("ok") == []
    assert val.validar_descricao("é" * 2600)  # 5200 bytes
    assert val.validar_descricao("a > b")


def test_site_obrigatorio_e_opcional():
    assert val.validar_descricao("sem site", "") == []
    assert val.validar_descricao("sem site", "meusite.com")
    assert val.validar_descricao("veja MeuSite.com", "meusite.com") == []


def test_tags():
    assert val.tamanho_tags(["a", "b c"]) == 1 + 3 + 2 + 1
    assert val.validar_tags(["x" * 300, "y" * 300])
    assert val.validar_tags(["a", "b"]) == []


def test_capa_png(tmp_path):
    ok = tmp_path / "capa.png"
    ok.write_bytes(util.png_falso(1080, 1920))
    assert val.validar_capa(str(ok), 2) == ([], [])
    quadrada = tmp_path / "q.png"
    quadrada.write_bytes(util.png_falso(1000, 1000))
    erros, avisos = val.validar_capa(str(quadrada), 2)
    assert erros == [] and any("9:16" in a for a in avisos)
    falsa = tmp_path / "falsa.png"
    falsa.write_bytes(b"nao sou imagem")
    assert val.validar_capa(str(falsa), 2)[0]
    assert val.validar_capa(None, 2) == ([], [])
    assert val.mime_capa(str(ok)) == "image/png"


def test_capa_grande_demais(tmp_path):
    grande = tmp_path / "g.png"
    grande.write_bytes(util.png_falso() + b"0" * 3_000_000)
    assert any("limite interno" in e for e in val.validar_capa(str(grande), 2)[0])


def test_mp4(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(util.mp4_falso(1080, 1920, 30))
    assert val.ler_mp4(str(v)) == (30.0, 1080, 1920)
    assert val.avaliar_video(val.ler_mp4(str(v)), 180) == ([], False)
    h = tmp_path / "h.mp4"
    h.write_bytes(util.mp4_falso(1920, 1080, 30))
    avisos, conf = val.avaliar_video(val.ler_mp4(str(h)), 180)
    assert conf and any("HORIZONTAL" in a for a in avisos)
    longo = tmp_path / "l.mp4"
    longo.write_bytes(util.mp4_falso(1080, 1920, 200))
    assert val.avaliar_video(val.ler_mp4(str(longo)), 180)[1]
    lixo = tmp_path / "x.mp4"
    lixo.write_bytes(b"lixo")
    assert val.ler_mp4(str(lixo)) is None
    assert val.avaliar_video(None, 180)[1] is False


def test_legenda(tmp_path):
    ok = tmp_path / "a.srt"
    ok.write_text(util.SRT, encoding="utf-8")
    assert val.validar_legenda(str(ok)) == []
    vazio = tmp_path / "v.srt"
    vazio.write_text("", encoding="utf-8")
    assert val.validar_legenda(str(vazio))
    texto = tmp_path / "t.srt"
    texto.write_text("só texto sem tempo", encoding="utf-8")
    assert val.validar_legenda(str(texto))
    assert val.validar_legenda(None) == []
    assert os.path.exists(str(ok))


def test_publish_at():
    from datetime import timedelta
    agora = util.agora_fixo()
    assert val.validar_publish_at(None, agora) == []
    assert val.validar_publish_at(agora - timedelta(minutes=1), agora)
    assert val.validar_publish_at(agora + timedelta(minutes=5), agora)
    assert val.validar_publish_at(agora + timedelta(minutes=20), agora) == []

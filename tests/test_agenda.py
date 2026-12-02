import json
from datetime import datetime, timedelta, timezone

import pytest

from tests import util
from yt_scheduler import Parar
from yt_scheduler import agenda as mag

TZ = mag.obter_fuso("America/Sao_Paulo")
SLOTS = ["ter 19:00", "qui 19:00", "dom 19:00"]


def test_fuso_e_utc():
    dt = datetime(2026, 12, 1, 19, 0, tzinfo=TZ)
    assert mag.para_utc_z(dt) == "2026-12-01T22:00:00Z"
    assert mag.formatar_local(dt, TZ) == "terça 01/12/2026 19:00"


def test_fuso_invalido():
    with pytest.raises(Parar):
        mag.obter_fuso("Nao/Existe")


def test_slot_invalido():
    with pytest.raises(Parar):
        mag.parse_slots(["xxx 19:00"])
    with pytest.raises(Parar):
        mag.parse_slots(["ter"])


def test_auto_distribui_em_ordem_sem_repetir():
    agora = util.agora_fixo(hora=12)  # terça 09:00 local
    datas = mag.proximos_slots(agora, 4, SLOTS, TZ, margem_min=15)
    locais = [d.astimezone(TZ).strftime("%a %d %H:%M") for d in datas]
    assert locais == ["Tue 01 19:00", "Thu 03 19:00", "Sun 06 19:00", "Tue 08 19:00"]
    assert len({mag.para_utc_z(d) for d in datas}) == 4


def test_margem_auto_pula_slot_de_hoje():
    agora = util.agora_fixo(hora=19)  # terça 16:00 local: 19h de hoje está a 3h
    com_margem_curta = mag.proximos_slots(agora, 1, SLOTS, TZ, margem_min=15)[0]
    com_margem_24h = mag.proximos_slots(agora, 1, SLOTS, TZ, margem_min=24 * 60)[0]
    assert com_margem_curta.astimezone(TZ).day == 1
    assert com_margem_24h.astimezone(TZ).day == 3  # quinta


def test_ocupados_sao_pulados():
    agora = util.agora_fixo()
    ocupados = {"2026-12-01T22:00:00Z"}
    d = mag.proximos_slots(agora, 1, SLOTS, TZ, ocupados)[0]
    assert d.astimezone(TZ).day == 3


def test_parse_ocupados():
    occ = mag.parse_ocupados("2026-12-01T19:00, 2026-12-03T19:00", TZ)
    assert occ == {"2026-12-01T22:00:00Z", "2026-12-03T22:00:00Z"}
    assert mag.parse_ocupados("", TZ) == set()
    with pytest.raises(Parar):
        mag.parse_ocupados("amanha", TZ)


def test_explicito_e_fora_do_padrao():
    dt = mag.parse_explicito("2026-12-02T10:00", TZ)
    assert mag.fora_do_padrao(dt, SLOTS, TZ)
    assert not mag.fora_do_padrao(mag.parse_explicito("2026-12-01T19:00", TZ), SLOTS, TZ)
    with pytest.raises(Parar):
        mag.parse_explicito("01/12/2026", TZ)


def test_agenda_json_e_log(tmp_path):
    caminho = str(tmp_path / "agenda.json")
    assert mag.ler_agenda_json(caminho) == []
    mag.gravar_agenda_json(caminho, "2026-12-01T22:00:00Z", "abc")
    assert json.load(open(caminho, encoding="utf-8"))["agendados"][0]["video_id"] == "abc"
    lote = tmp_path / "l1"
    lote.mkdir()
    (lote / "publicacoes.log").write_text(json.dumps({"publishAt_utc": "2026-12-03T22:00:00Z"}) + "\n")
    assert mag.slots_ocupados(str(tmp_path), caminho) == {"2026-12-01T22:00:00Z", "2026-12-03T22:00:00Z"}


def test_sem_slots_levanta():
    with pytest.raises(Parar):
        mag.proximos_slots(datetime.now(timezone.utc) + timedelta(0), 1, [], TZ)

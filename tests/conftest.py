import pytest

from tests import util  # noqa: F401  (garante o sys.path)


@pytest.fixture(autouse=True)
def ambiente_limpo(monkeypatch, tmp_path):
    for var in ("YT_SCHEDULER_CONFIG", "YT_SCHEDULER_LOTES", "YT_SCHEDULER_CLIENT_SECRET",
                "YT_SCHEDULER_KEYRING_SERVICE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))


@pytest.fixture
def projeto(tmp_path):
    raiz = tmp_path / "lotes"
    raiz.mkdir()
    cfg = util.escrever_config(str(tmp_path), str(raiz))
    return {"tmp": tmp_path, "lotes": str(raiz), "config": cfg}

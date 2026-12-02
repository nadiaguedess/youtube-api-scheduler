"""Configuração (config.toml + variáveis de ambiente / .env). Nunca guarda segredos."""
import os
import re
import tomllib
from dataclasses import dataclass, field

from . import Parar

PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAMINHO_PADRAO = os.path.join(PASTA_PROJETO, "config.toml")
RAIZ_LOTES_PADRAO = os.path.join(PASTA_PROJETO, "lotes")
SERVICO_COFRE_PADRAO = "youtube-api-scheduler"

VAR_CONFIG = "YT_SCHEDULER_CONFIG"
VAR_LOTES = "YT_SCHEDULER_LOTES"
VAR_CLIENT_SECRET = "YT_SCHEDULER_CLIENT_SECRET"
VAR_COFRE = "YT_SCHEDULER_KEYRING_SERVICE"


@dataclass
class Config:
    idioma: str = "pt-BR"
    categoria_id: str = "27"
    regiao: str = "BR"
    feito_para_criancas: bool = False
    conteudo_sintetico: bool = False
    product_placement_pago: bool = False
    notificar_inscritos: bool = False
    incluir_hashtag_shorts: bool = True
    site_obrigatorio: str = ""
    canal_esperado_nome: str = ""
    canal_esperado_id: str = ""
    capa_modo: str = "auto"
    capa_max_mb: float = 2
    legenda_modo: str = "auto"
    legenda_nome: str = "Legenda"
    padrao_video: str = "*.mp4"
    slots: list = field(default_factory=lambda: ["ter 19:00", "qui 19:00", "dom 19:00"])
    fuso: str = "America/Sao_Paulo"
    margem_min: int = 15
    margem_auto_horas: float = 24
    max_duracao_s: int = 180
    raiz_lotes: str = RAIZ_LOTES_PADRAO
    caminho: str = CAMINHO_PADRAO
    caminho_agenda: str = os.path.join(PASTA_PROJETO, "agenda.json")


def carregar_dotenv(caminho=None):
    """Lê um .env simples (CHAVE=valor) sem sobrescrever o que já está no ambiente."""
    caminho = caminho or os.path.join(PASTA_PROJETO, ".env")
    if not os.path.isfile(caminho):
        return
    with open(caminho, encoding="utf-8-sig") as f:
        for linha in f:
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            chave, _, valor = linha.partition("=")
            valor = valor.strip().strip('"').strip("'")
            if chave.strip() and valor:
                os.environ.setdefault(chave.strip(), valor)


def carregar(caminho=None):
    caminho = caminho or os.environ.get(VAR_CONFIG) or CAMINHO_PADRAO
    dados = {}
    if os.path.exists(caminho):
        with open(caminho, "rb") as f:
            dados = tomllib.load(f)
    cfg = Config()
    for chave, valor in dados.items():
        if hasattr(cfg, chave):
            setattr(cfg, chave, valor)
    cfg.caminho = caminho
    cfg.caminho_agenda = os.path.join(os.path.dirname(os.path.abspath(caminho)), "agenda.json")
    if os.environ.get(VAR_LOTES):
        cfg.raiz_lotes = os.environ[VAR_LOTES]
    if cfg.capa_modo not in ("auto", "sempre", "nunca"):
        raise Parar(f"capa_modo inválido: {cfg.capa_modo!r} (use auto, sempre ou nunca)")
    if cfg.legenda_modo not in ("auto", "nunca"):
        raise Parar(f"legenda_modo inválido: {cfg.legenda_modo!r} (use auto ou nunca)")
    return cfg


def servico_cofre():
    return os.environ.get(VAR_COFRE) or SERVICO_COFRE_PADRAO


def caminho_client_secret():
    """Caminho do client_secret.json. Vem de YT_SCHEDULER_CLIENT_SECRET.

    O código nunca abre nem imprime este arquivo; quem lê é a biblioteca de OAuth.
    """
    if os.environ.get(VAR_CLIENT_SECRET):
        return os.path.expanduser(os.environ[VAR_CLIENT_SECRET])
    return os.path.join(os.path.expanduser("~"), ".youtube-api-scheduler", "client_secret.json")


def client_secret_existe():
    return os.path.exists(caminho_client_secret())


def gravar_canal_id(caminho, canal_id):
    """Grava canal_esperado_id no config.toml (um id de canal não é segredo, mas é só seu)."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", canal_id or ""):
        raise Parar("id de canal com formato inesperado; nada foi gravado")
    texto = ""
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            texto = f.read()
    linha = f'canal_esperado_id = "{canal_id}"'
    if re.search(r"(?m)^canal_esperado_id\s*=.*$", texto):
        texto = re.sub(r"(?m)^canal_esperado_id\s*=.*$", linha, texto)
    else:
        texto = texto.rstrip("\n") + "\n" + linha + "\n"
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)

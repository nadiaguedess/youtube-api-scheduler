"""Autorização OAuth (só no modo real). O refresh token fica só no cofre do sistema (keyring)."""
from . import Parar, config

ESCOPOS = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",  # necessário para enviar legenda (captions.insert)
]
USUARIO_COFRE = "canal"
AVISO_CONTA = (
    "Na tela do Google, escolha o canal que vai receber os vídeos "
    "(se for um canal de marca, escolha a marca, não a conta pessoal)."
)


def _flow_cls():
    from google_auth_oauthlib.flow import InstalledAppFlow
    return InstalledAppFlow


def _keyring():
    import keyring
    return keyring


def _exigir_client_secret():
    if not config.client_secret_existe():
        raise Parar(
            f"client_secret não encontrado. Defina a variável {config.VAR_CLIENT_SECRET} com o caminho "
            "do arquivo (fora de pastas sincronizadas e fora do repositório). "
            "Veja o passo a passo no README."
        )
    return config.caminho_client_secret()


def autorizar(saida=print, flow_cls=None, keyring_mod=None):
    """Abre o navegador, guarda só o refresh token no cofre e devolve as credenciais."""
    caminho = _exigir_client_secret()
    flow_cls = flow_cls or _flow_cls()
    keyring_mod = keyring_mod or _keyring()
    saida(AVISO_CONTA)
    flow = flow_cls.from_client_secrets_file(caminho, scopes=ESCOPOS)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    if not getattr(creds, "refresh_token", None):
        raise Parar("o Google não devolveu refresh token; rode --autorizar de novo")
    keyring_mod.set_password(config.servico_cofre(), USUARIO_COFRE, creds.refresh_token)
    saida("Autorizado. O token ficou guardado no cofre de credenciais do sistema.")
    return creds


def carregar_credenciais(flow_cls=None, keyring_mod=None, cred_cls=None):
    caminho = _exigir_client_secret()
    keyring_mod = keyring_mod or _keyring()
    token = keyring_mod.get_password(config.servico_cofre(), USUARIO_COFRE)
    if not token:
        raise Parar("nenhuma autorização no cofre: rode  python publicar.py --autorizar")
    flow_cls = flow_cls or _flow_cls()
    # A biblioteca de OAuth lê o client_secret; o nosso código nunca abre o arquivo.
    flow = flow_cls.from_client_secrets_file(caminho, scopes=ESCOPOS)
    cc = flow.client_config
    if cred_cls is None:
        from google.oauth2.credentials import Credentials as cred_cls
    return cred_cls(
        None, refresh_token=token, token_uri=cc["token_uri"],
        client_id=cc["client_id"], client_secret=cc["client_secret"], scopes=ESCOPOS,
    )


def construir_youtube(creds):
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def youtube_do_cofre():
    return construir_youtube(carregar_credenciais())


def apagar_do_cofre(keyring_mod=None):
    keyring_mod = keyring_mod or _keyring()
    try:
        keyring_mod.delete_password(config.servico_cofre(), USUARIO_COFRE)
        return True
    except Exception:  # noqa: BLE001 - entrada inexistente
        return False

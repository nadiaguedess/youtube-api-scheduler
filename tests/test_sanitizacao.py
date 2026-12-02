"""Garante que o repositório não carrega segredos nem dados internos/pessoais.

Roda sobre todos os arquivos de texto versionáveis (respeitando o que o .gitignore exclui na prática:
.venv, caches, lotes locais). Se este teste falhar, NÃO publique o repositório.
"""
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IGNORAR_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", "lotes", "node_modules"}
IGNORAR_ARQS = {"test_sanitizacao.py"}  # este arquivo precisa citar os termos proibidos
EXTENSOES_BINARIAS = {".png", ".jpg", ".jpeg", ".mp4", ".pyc", ".zip"}

# Termos que nunca podem aparecer (construídos por partes para não acusar a si mesmo).
PROIBIDOS = [
    "wa" + "ve" + r"\s*qua" + "ntum", "ap" + "p" + r"\s*wa" + "ve", "wa" + "ve_yt", "wa" + "veyoutube",
    "youtube" + r"\s*wa" + "ve", "wa" + "vequ" + "antum", "na" + "dia", "n\u00e1" + "dia", "drop" + "box",
    "caz" + "ito",
    "schu" + "mann", "cadu" + "ceu", "caduc" + "eu", "H2Nq" + "BbllWM", "EhvC" + "h0TJleA", "tosh" + "iba",
    r"c:\\us" + "ers",
]
# Formatos de segredo do Google/OAuth.
PADROES_SEGREDO = [
    r"AIza[0-9A-Za-z_\-]{20,}",          # chave de API
    r"ya29\.[0-9A-Za-z_\-]{20,}",        # access token
    r"1//[0-9A-Za-z_\-]{30,}",           # refresh token
    r"GOCSPX-[0-9A-Za-z_\-]{10,}",       # client secret
    r"[0-9]{8,}-[0-9a-z]{20,}\.apps\.googleusercontent\.com",  # client id
]
# Exceções pontuais e esperadas: arquivo -> trechos removidos antes da checagem
# (copyright e a identidade pública usada em links/crédito do README).
_PUBLICO = [r"nadiaguedess", r"nadiagueds", r"Feito por N[aá]dia"]  # identidade pública do projeto (links e crédito)
EXCECOES = {
    "LICENSE": [r"n[aá]dia guedes"],
    "README.md": _PUBLICO,
    "tests/test_repositorio.py": _PUBLICO,
}
NOMES_PROIBIDOS_DE_ARQUIVO = ("client_secret", "token", ".env", "credentials")
NOMES_PERMITIDOS = {".env.example"}


def arquivos():
    for pasta, dirs, nomes in os.walk(RAIZ):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS]
        for nome in nomes:
            yield os.path.join(pasta, nome)


def texto(caminho):
    if os.path.splitext(caminho)[1].lower() in EXTENSOES_BINARIAS:
        return ""
    with open(caminho, encoding="utf-8", errors="replace") as f:
        return f.read()


def test_nenhum_termo_interno():
    achados = []
    for caminho in arquivos():
        nome = os.path.basename(caminho)
        if nome in IGNORAR_ARQS:
            continue
        conteudo = texto(caminho)
        for permitido in EXCECOES.get(os.path.relpath(caminho, RAIZ).replace(os.sep, "/"), []):
            conteudo = re.sub(permitido, "", conteudo, flags=re.IGNORECASE)
        for termo in PROIBIDOS:
            for m in re.finditer(termo, conteudo, flags=re.IGNORECASE):
                achados.append(f"{os.path.relpath(caminho, RAIZ)}: {m.group(0)!r}")
    assert not achados, "termos proibidos encontrados:\n" + "\n".join(achados)


def test_nenhum_segredo_no_formato_do_google():
    achados = []
    for caminho in arquivos():
        if os.path.basename(caminho) in IGNORAR_ARQS:
            continue
        conteudo = texto(caminho)
        for padrao in PADROES_SEGREDO:
            if re.search(padrao, conteudo):
                achados.append(f"{os.path.relpath(caminho, RAIZ)}: {padrao}")
    assert not achados, "possíveis segredos encontrados:\n" + "\n".join(achados)


def test_nenhum_arquivo_sensivel_no_repositorio():
    achados = []
    for caminho in arquivos():
        nome = os.path.basename(caminho).lower()
        if nome in NOMES_PERMITIDOS or nome.startswith("requirements") or nome == "test_sanitizacao.py":
            continue
        if nome.startswith(("client_secret", ".env", "token", "credentials")) or nome.endswith(
                (".pem", ".key", ".mp4", ".log")) or nome in ("config.toml", "agenda.json"):
            achados.append(os.path.relpath(caminho, RAIZ))
    assert not achados, "arquivos que não podem ser versionados:\n" + "\n".join(achados)


def test_gitignore_cobre_segredos():
    with open(os.path.join(RAIZ, ".gitignore"), encoding="utf-8") as f:
        linhas = {linha.strip() for linha in f if linha.strip() and not linha.startswith("#")}
    for obrigatorio in (".env", ".env.*", "client_secret*.json", "token*.json", ".venv/", "*.log",
                        "*.mp4", "config.toml", "agenda.json", "__pycache__/"):
        assert obrigatorio in linhas, f".gitignore precisa cobrir {obrigatorio}"


def test_licenca_mit_e_arquivos_essenciais():
    for nome in ("LICENSE", "README.md", ".env.example", "config.exemplo.toml", "requirements.txt"):
        assert os.path.isfile(os.path.join(RAIZ, nome)), f"falta {nome}"
    with open(os.path.join(RAIZ, "LICENSE"), encoding="utf-8") as f:
        assert f.read().startswith("MIT License")


def test_env_example_sem_valores_secretos():
    with open(os.path.join(RAIZ, ".env.example"), encoding="utf-8") as f:
        for linha in f:
            if linha.strip() and not linha.startswith("#") and "=" in linha:
                valor = linha.split("=", 1)[1].strip()
                assert not re.search(r"[A-Za-z0-9_\-]{30,}", valor), f"valor suspeito em .env.example: {linha.strip()}"

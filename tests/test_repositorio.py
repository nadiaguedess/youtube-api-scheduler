"""Confere a vitrine do repositório: banner, links relativos do README e modelos de Issue."""
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ler(caminho):
    with open(os.path.join(RAIZ, caminho), encoding="utf-8") as f:
        return f.read()


def test_banner_existe_e_e_png_1280x640():
    import struct
    with open(os.path.join(RAIZ, "assets", "banner.png"), "rb") as f:
        cab = f.read(24)
    assert cab.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", cab[16:24]) == (1280, 640)
    assert "![youtube-api-scheduler](assets/banner.png)" in ler("README.md")


def test_links_relativos_do_readme_existem():
    readme = ler("README.md")
    alvos = re.findall(r"\]\(([^)#\s]+)\)", readme)
    locais = [a for a in alvos if not a.startswith(("http://", "https://", "mailto:"))]
    assert locais, "o README deveria ter links relativos"
    for alvo in locais:
        assert os.path.exists(os.path.join(RAIZ, alvo)), f"link quebrado no README: {alvo}"


def test_modelos_de_issue_batem_com_os_links_do_readme():
    readme = ler("README.md")
    usados = set(re.findall(r"issues/new\?template=([\w.-]+)", readme))
    assert usados == {"bug.md", "sugestao.md", "compartilhar-exemplo.md"}
    for nome in usados:
        modelo = ler(os.path.join(".github", "ISSUE_TEMPLATE", nome))
        assert modelo.startswith("---\nname:")


def test_readme_tem_as_secoes_da_vitrine():
    readme = ler("README.md")
    for titulo in ("**Para quem é:**", "**No primeiro dia dá para:**", "## Quickstart em 3 minutos",
                   "## Como está organizado", "## Testou? Conta pra gente", "## Licença e créditos"):
        assert titulo in readme, f"falta no README: {titulo}"
    assert "<sub>Feito por Nádia" in readme


def test_readme_nao_tem_placeholder():
    readme = ler("README.md")
    assert "<URL" not in readme and "TODO" not in readme
    assert "git clone https://github.com/nadiaguedess/youtube-api-scheduler.git" in readme

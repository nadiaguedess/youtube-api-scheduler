"""Leitura dos lotes e episódios (somente leitura na pasta dos vídeos)."""
import fnmatch
import os
import re
from dataclasses import dataclass, field

from . import Parar


def ordem_natural(texto):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", texto)]


def ler_txt(caminho):
    """Lê em UTF-8 aceitando BOM e tira os espaços das pontas."""
    with open(caminho, encoding="utf-8-sig") as f:
        return f.read().strip()


# Virgula separa tags, exceto quando está entre dois digitos ("7,5 mil").
_SEP_TAGS = re.compile(r"(?<!\d),|,(?!\d)")


def parse_tags(texto):
    tags = []
    for linha in texto.splitlines():
        for parte in _SEP_TAGS.split(linha):
            tag = parte.strip().lstrip("#").strip()
            if tag:
                tags.append(tag)
    return tags


@dataclass
class Episodio:
    lote: str
    nome: str
    pasta: str
    mp4: str = None
    titulo: str = ""
    descricao: str = ""
    tags: list = field(default_factory=list)
    capa: str = None
    legenda: str = None
    erros: list = field(default_factory=list)
    avisos: list = field(default_factory=list)

    @property
    def pasta_lote(self):
        return os.path.dirname(self.pasta)


def pasta_do_lote(raiz, lote):
    pasta = os.path.join(raiz, lote)
    if not os.path.isdir(pasta):
        raise Parar(f"lote não encontrado: {lote}")
    return pasta


def listar_episodios(raiz, lote, episodio=None):
    pasta = pasta_do_lote(raiz, lote)
    if episodio:
        if not os.path.isdir(os.path.join(pasta, episodio)):
            raise Parar(f"episodio não encontrado no lote {lote}: {episodio}")
        return [episodio]
    nomes = [n for n in os.listdir(pasta) if os.path.isdir(os.path.join(pasta, n))]
    if not nomes:
        raise Parar(f"o lote {lote} não tem episódios")
    return sorted(nomes, key=ordem_natural)


def carregar_episodio(raiz, lote, nome, padrao_video="*.mp4"):
    pasta = os.path.join(raiz, lote, nome)
    ep = Episodio(lote=lote, nome=nome, pasta=pasta)
    arquivos = os.listdir(pasta)

    mp4s = [a for a in arquivos if fnmatch.fnmatch(a.lower(), padrao_video.lower())]
    if len(mp4s) == 0:
        ep.erros.append(f"nenhum arquivo {padrao_video} no episódio")
    elif len(mp4s) > 1:
        ep.erros.append(f"mais de um arquivo {padrao_video} no episódio: {', '.join(sorted(mp4s))}")
    else:
        ep.mp4 = os.path.join(pasta, mp4s[0])
        if os.path.getsize(ep.mp4) == 0:
            ep.erros.append(f"{mp4s[0]} está vazio")

    for nome_txt, attr in (("titulo.txt", "titulo"), ("descricao.txt", "descricao"), ("tags.txt", "tags")):
        caminho = os.path.join(pasta, nome_txt)
        if not os.path.isfile(caminho):
            ep.erros.append(f"falta {nome_txt}")
            continue
        texto = ler_txt(caminho)
        if not texto:
            ep.erros.append(f"{nome_txt} está vazio")
            continue
        setattr(ep, attr, parse_tags(texto) if attr == "tags" else texto)

    for nome_capa in ("capa.png", "capa.jpg"):
        caminho = os.path.join(pasta, nome_capa)
        if os.path.isfile(caminho):
            ep.capa = caminho
            break
    if ep.capa is None:
        ep.avisos.append("sem capa.png/capa.jpg: o episódio segue sem capa (CAPA PENDENTE)")

    srts = sorted(a for a in arquivos if a.lower().endswith(".srt") and os.path.isfile(os.path.join(pasta, a)))
    if len(srts) == 1:
        ep.legenda = os.path.join(pasta, srts[0])
    elif len(srts) > 1:
        ep.erros.append(f"mais de um arquivo .srt no episódio: {', '.join(srts)}")
    return ep


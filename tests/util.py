"""Apoio dos testes: MP4/PNG falsos, cliente YouTube falso, fluxo OAuth e cofre falsos."""
import os
import struct
import sys
import zlib
from datetime import datetime, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import publicar  # noqa: E402


def caixa(tipo, conteudo):
    return struct.pack(">I4s", 8 + len(conteudo), tipo) + conteudo


def mp4_falso(largura=1080, altura=1920, duracao_s=30):
    mvhd = caixa(b"mvhd", struct.pack(">B3xIIII", 0, 0, 0, 1000, duracao_s * 1000) + b"\0" * 80)
    matriz = struct.pack(">9i", 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
    tkhd = caixa(b"tkhd", struct.pack(">B3xIIIII", 0, 0, 0, 1, 0, 0) + b"\0" * 16
                 + matriz + struct.pack(">II", largura << 16, altura << 16))
    moov = caixa(b"moov", mvhd + caixa(b"trak", tkhd))
    return caixa(b"ftyp", b"isom\0\0\0\0isom") + moov


def png_falso(largura=1080, altura=1920):
    def chunk(tipo, dados):
        c = struct.pack(">I", len(dados)) + tipo + dados
        return c + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IEND", b"")


SRT = "1\n00:00:00,000 --> 00:00:02,000\nOlá\n"


def criar_episodio(raiz, lote="lote1", nome="ep1", mp4=True, capa=True, srt=True, descricao="Descrição de teste",
                   largura=1080, altura=1920, duracao_s=30):
    pasta = os.path.join(raiz, lote, nome)
    os.makedirs(pasta, exist_ok=True)
    if mp4:
        with open(os.path.join(pasta, "video.mp4"), "wb") as f:
            f.write(mp4_falso(largura, altura, duracao_s))
    for arq, texto in (("titulo.txt", f"Título {nome}"), ("descricao.txt", descricao), ("tags.txt", "um, dois, tres")):
        with open(os.path.join(pasta, arq), "w", encoding="utf-8") as f:
            f.write(texto)
    if capa:
        with open(os.path.join(pasta, "capa.png"), "wb") as f:
            f.write(png_falso())
    if srt:
        with open(os.path.join(pasta, "legenda.srt"), "w", encoding="utf-8") as f:
            f.write(SRT)
    return pasta


def escrever_config(pasta, raiz_lotes, extra=""):
    caminho = os.path.join(pasta, "config.toml")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(f'raiz_lotes = {str(raiz_lotes)!r}\nfuso = "America/Sao_Paulo"\n{extra}\n')
    return caminho


class Exec:
    def __init__(self, resultado=None, erro=None):
        self.resultado, self.erro = resultado, erro

    def execute(self):
        if self.erro:
            raise self.erro
        return self.resultado


class Req:
    """Pedido de upload resumível falso: termina no primeiro next_chunk."""
    def __init__(self, id_="vid123"):
        self.id_ = id_

    def next_chunk(self):
        return None, {"id": self.id_}


class YouTubeFalso:
    def __init__(self, canal_id="CANAL_TESTE", canal_nome="Canal de Teste", long_uploads="allowed",
                 erro_legenda=None, erro_capa=None):
        self.canal = {"id": canal_id, "snippet": {"title": canal_nome, "customUrl": "@teste"},
                      "status": {"longUploadsStatus": long_uploads}}
        self.chamadas = []
        self.erro_legenda, self.erro_capa = erro_legenda, erro_capa

    def channels(self):
        outer = self

        class C:
            def list(self, **kw):
                outer.chamadas.append(("channels.list", kw))
                return Exec({"items": [outer.canal]})
        return C()

    def videoCategories(self):
        outer = self

        class C:
            def list(self, **kw):
                outer.chamadas.append(("videoCategories.list", kw))
                return Exec({"items": [{"id": "27", "snippet": {"title": "Educação", "assignable": True}}]})
        return C()

    def videos(self):
        outer = self

        class V:
            def insert(self, **kw):
                outer.chamadas.append(("videos.insert", kw))
                return Req()

            def list(self, **kw):
                outer.chamadas.append(("videos.list", kw))
                return Exec({"items": [{"processingDetails": {"processingStatus": "succeeded"}}]})
        return V()

    def thumbnails(self):
        outer = self

        class T:
            def set(self, **kw):
                outer.chamadas.append(("thumbnails.set", kw))
                return Exec({}, outer.erro_capa)
        return T()

    def captions(self):
        outer = self

        class Cap:
            def insert(self, **kw):
                outer.chamadas.append(("captions.insert", kw))
                return Exec({}, outer.erro_legenda)
        return Cap()

    def nomes(self):
        return [c[0] for c in self.chamadas]


def midia_falsa(caminho, mimetype=None, resumable=True):
    return ("midia", os.path.basename(caminho), mimetype)


def agora_fixo(ano=2026, mes=12, dia=1, hora=12, minuto=0):
    """2026-12-01 é uma terça-feira. 12:00 UTC = 09:00 em America/Sao_Paulo."""
    return datetime(ano, mes, dia, hora, minuto, tzinfo=timezone.utc)


def rodar(argv, entradas=(), **kw):
    """Roda main() com entradas simuladas. Devolve (código, linhas_de_saída)."""
    fila = list(entradas)
    linhas = []

    def entrada(prompt=""):
        linhas.append(prompt)
        if not fila:
            raise AssertionError(f"entrada inesperada: {prompt!r}")
        return fila.pop(0)

    kw.setdefault("agora", agora_fixo())
    kw.setdefault("dormir", lambda s: None)
    codigo = publicar.main(argv, entrada=entrada, saida=linhas.append, **kw)
    return codigo, "\n".join(linhas)


class CredsFalsas:
    refresh_token = "REFRESH_TOKEN_FALSO"


class FlowFalso:
    escopos = None
    client_config = {"token_uri": "https://exemplo/token", "client_id": "id", "client_secret": "s"}

    @classmethod
    def from_client_secrets_file(cls, caminho, scopes=None):
        cls.escopos = list(scopes or [])
        return cls()

    def run_local_server(self, **kw):
        return CredsFalsas()


class CofreFalso:
    def __init__(self):
        self.dados = {}

    def set_password(self, servico, usuario, valor):
        self.dados[(servico, usuario)] = valor

    def get_password(self, servico, usuario):
        return self.dados.get((servico, usuario))

    def delete_password(self, servico, usuario):
        if (servico, usuario) not in self.dados:
            raise KeyError("sem entrada")
        del self.dados[(servico, usuario)]

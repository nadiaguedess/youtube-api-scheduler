"""Validações de cada episódio (rodam sempre, inclusive no --simular)."""
import os
import struct
from datetime import timedelta

PNG_SIG = b"\x89PNG\r\n\x1a\n"
JPG_SIG = b"\xff\xd8\xff"


def adicionar_shorts(descricao, ativo=True):
    """Acrescenta #Shorts no fim, só se ainda não houver (sem diferenciar maiúsculas)."""
    if not ativo or "#shorts" in descricao.lower():
        return descricao
    texto = descricao.rstrip()
    ultima = texto.splitlines()[-1] if texto else ""
    if ultima.startswith("#"):
        return texto + " #Shorts"
    return (texto + "\n\n#Shorts") if texto else "#Shorts"


def validar_titulo(titulo):
    erros = []
    if not (1 <= len(titulo) <= 100):
        erros.append(f"título com {len(titulo)} caracteres (precisa ter de 1 a 100)")
    if "<" in titulo or ">" in titulo:
        erros.append("título contém < ou >")
    return erros


def validar_descricao(descricao, site_obrigatorio=""):
    """Recebe a descrição JÁ com #Shorts. Se site_obrigatorio estiver definido, ele precisa constar."""
    erros = []
    n = len(descricao.encode("utf-8"))
    if n > 5000:
        erros.append(f"descrição com {n} bytes em UTF-8 (limite 5000, já contando o #Shorts)")
    if "<" in descricao or ">" in descricao:
        erros.append("descrição contém < ou >")
    if site_obrigatorio and site_obrigatorio.lower() not in descricao.lower():
        erros.append(f"descrição não contém {site_obrigatorio}")
    return erros


def validar_legenda(caminho):
    """Confere o .srt (não vazio, até 100 MB e com ao menos um marcador de tempo)."""
    if not caminho:
        return []
    erros = []
    tamanho = os.path.getsize(caminho)
    nome = os.path.basename(caminho)
    if tamanho == 0:
        return [f"{nome} está vazio"]
    if tamanho > 100 * 1024 * 1024:
        erros.append(f"{nome} passa de 100 MB (limite da API)")
    with open(caminho, encoding="utf-8-sig", errors="replace") as f:
        if "-->" not in f.read(65536):
            erros.append(f"{nome} não parece um .srt (nenhum marcador de tempo '-->' encontrado)")
    return erros


def tamanho_tags(tags):
    """Regra da doc: virgulas entre tags contam; tag com espaco conta as aspas (+2)."""
    if not tags:
        return 0
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + (len(tags) - 1)


def validar_tags(tags):
    n = tamanho_tags(tags)
    if n > 500:
        return [f"tags somam {n} caracteres pela regra da doc (limite 500)"]
    return []


def tipo_imagem(cabecalho):
    if cabecalho.startswith(PNG_SIG):
        return "png"
    if cabecalho.startswith(JPG_SIG):
        return "jpg"
    return None


def dimensoes_imagem(caminho):
    with open(caminho, "rb") as f:
        dados = f.read(64 * 1024)
    tipo = tipo_imagem(dados)
    if tipo == "png" and len(dados) >= 24 and dados[12:16] == b"IHDR":
        return struct.unpack(">II", dados[16:24])
    if tipo == "jpg":
        with open(caminho, "rb") as f:
            dados = f.read()
        i = 2
        while i + 9 < len(dados):
            if dados[i] != 0xFF:
                i += 1
                continue
            marcador = dados[i + 1]
            if marcador in (0xD8, 0x01) or 0xD0 <= marcador <= 0xD7:
                i += 2
                continue
            tamanho = struct.unpack(">H", dados[i + 2:i + 4])[0]
            if marcador in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                altura, largura = struct.unpack(">HH", dados[i + 5:i + 9])
                return largura, altura
            i += 2 + tamanho
    return None


def mime_capa(caminho):
    with open(caminho, "rb") as f:
        tipo = tipo_imagem(f.read(8))
    return {"png": "image/png", "jpg": "image/jpeg"}.get(tipo)


def validar_capa(caminho, max_mb):
    """Devolve (erros, avisos). Capa ausente não é erro (vira capa pendente)."""
    if not caminho:
        return [], []
    erros, avisos = [], []
    tamanho = os.path.getsize(caminho)
    limite = int(max_mb * 1024 * 1024)
    if tamanho > limite:
        erros.append(f"capa com {tamanho} bytes (limite interno {max_mb} MB = {limite} bytes)")
    with open(caminho, "rb") as f:
        tipo = tipo_imagem(f.read(8))
    if tipo is None:
        erros.append(f"{os.path.basename(caminho)} não é PNG nem JPG (conferido pelos bytes iniciais)")
        return erros, avisos
    dims = dimensoes_imagem(caminho)
    if dims is None:
        avisos.append("não consegui ler as dimensões da capa")
    else:
        w, h = dims
        if abs(w / h - 9 / 16) > 0.01:
            avisos.append(f"capa {w}x{h} não é 9:16 (para Shorts prefira 9:16)")
    return erros, avisos


# ---------- MP4 em Python puro (moov/mvhd e tkhd) ----------

def _caixas(f, inicio, fim):
    pos = inicio
    while pos + 8 <= fim:
        f.seek(pos)
        cab = f.read(8)
        if len(cab) < 8:
            return
        tamanho, tipo = struct.unpack(">I4s", cab)
        cab_len = 8
        if tamanho == 1:
            tamanho = struct.unpack(">Q", f.read(8))[0]
            cab_len = 16
        elif tamanho == 0:
            tamanho = fim - pos
        if tamanho < cab_len:
            return
        yield tipo, pos + cab_len, pos + tamanho
        pos += tamanho


def ler_mp4(caminho):
    """Devolve (duracao_s, largura, altura) ou None se não conseguir medir."""
    try:
        fim_arquivo = os.path.getsize(caminho)
        with open(caminho, "rb") as f:
            moov = next(((i, e) for t, i, e in _caixas(f, 0, fim_arquivo) if t == b"moov"), None)
            if not moov:
                return None
            duracao = None
            dims = None
            for tipo, ini, fim in list(_caixas(f, *moov)):
                if tipo == b"mvhd":
                    f.seek(ini)
                    versao = f.read(1)[0]
                    f.read(3)
                    if versao == 1:
                        f.read(16)
                        escala, dur = struct.unpack(">IQ", f.read(12))
                    else:
                        f.read(8)
                        escala, dur = struct.unpack(">II", f.read(8))
                    if escala:
                        duracao = dur / escala
                elif tipo == b"trak" and dims is None:
                    for t2, i2, _e2 in list(_caixas(f, ini, fim)):
                        if t2 != b"tkhd":
                            continue
                        f.seek(i2)
                        versao = f.read(1)[0]
                        f.read(3)
                        f.read(32 if versao == 1 else 20)
                        f.read(16)  # reservado, layer, grupo, volume, reservado
                        matriz = struct.unpack(">9i", f.read(36))
                        w, h = struct.unpack(">II", f.read(8))
                        w, h = w >> 16, h >> 16
                        if w and h:
                            a, b = matriz[0], matriz[1]
                            if a == 0 and b != 0:  # rotacao de 90/270 graus
                                w, h = h, w
                            dims = (w, h)
            if duracao is None or dims is None:
                return None
            return duracao, dims[0], dims[1]
    except (OSError, struct.error, IndexError, ValueError):
        return None


def avaliar_video(info, max_duracao_s):
    """Devolve (avisos, precisa_confirmacao_a_parte)."""
    if info is None:
        return ["duração ou formato não verificado"], False
    dur, w, h = info
    avisos = []
    if w > h:
        avisos.append(f"!!! VÍDEO HORIZONTAL ({w}x{h}): não será classificado como Short !!!")
    if dur > max_duracao_s:
        avisos.append(f"!!! VÍDEO COM {dur:.1f} s (limite {max_duracao_s} s para Short) !!!")
    return avisos, bool(avisos)


def validar_publish_at(quando_utc, agora_utc, margem_min=15):
    if quando_utc is None:
        return []
    if quando_utc <= agora_utc:
        return ["publishAt no passado (publicaria na hora): bloqueado"]
    if quando_utc < agora_utc + timedelta(minutes=margem_min):
        return [f"publishAt a menos de {margem_min} min de agora: bloqueado"]
    return []


"""Conferência do canal autenticado e da categoria (só no modo real)."""
from . import Parar


def obter_canal(youtube):
    resp = youtube.channels().list(part="snippet,status", mine=True).execute()
    itens = resp.get("items", []) or []
    if len(itens) != 1:
        raise Parar(f"channels.list(mine=true) devolveu {len(itens)} canais (esperado 1): nada foi enviado")
    c = itens[0]
    return {
        "id": c.get("id", ""),
        "nome": c.get("snippet", {}).get("title", ""),
        "custom_url": c.get("snippet", {}).get("customUrl", ""),
        "long_uploads": c.get("status", {}).get("longUploadsStatus"),
    }


def conferir_canal(youtube, cfg, entrada, saida, automatico=False):
    """Para sem enviar nada se o canal autenticado não for o esperado."""
    info = obter_canal(youtube)
    saida(f"Canal autenticado: {info['nome']} ({info['id']})")
    if cfg.canal_esperado_id:
        if info["id"] != cfg.canal_esperado_id:
            raise Parar(
                f"o canal autenticado ({info['nome']}, {info['id']}) não é o esperado "
                f"({cfg.canal_esperado_id}): nada foi enviado. Rode --autorizar escolhendo o canal certo."
            )
        return info
    if cfg.canal_esperado_nome and info["nome"] != cfg.canal_esperado_nome:
        raise Parar(f"o canal autenticado ({info['nome']}) não é '{cfg.canal_esperado_nome}': nada foi enviado.")
    if automatico:
        raise Parar("modo automático exige canal_esperado_id no config.toml (rode --autorizar uma vez)")
    saida("canal_esperado_id ainda vazio no config.toml: conferência manual.")
    resp = entrada(f"Este é mesmo o canal '{info['nome']}' ({info['id']})? Digite CONFIRMO: ")
    if resp.strip() != "CONFIRMO":
        raise Parar("canal não confirmado: nada foi enviado")
    return info


def conferir_categoria(youtube, categoria_id, regiao="BR"):
    resp = youtube.videoCategories().list(part="snippet", regionCode=regiao, hl="pt_BR").execute()
    itens = resp.get("items", []) or []
    for item in itens:
        if item.get("id") == categoria_id:
            if item.get("snippet", {}).get("assignable") is True:
                return item["snippet"].get("title", "")
            break
    lista = ", ".join(
        f"{i.get('id')}={i.get('snippet', {}).get('title')}"
        f"{'' if i.get('snippet', {}).get('assignable') else '(não atribuível)'}"
        for i in itens
    )
    raise Parar(f"categoria {categoria_id} não existe ou não é atribuível em {regiao}. Categorias: {lista}")

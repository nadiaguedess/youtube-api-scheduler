"""youtube-api-scheduler: envio e agendamento de Shorts pela YouTube Data API v3.

Os módulos deste pacote NÃO importam bibliotecas do Google nem a keyring no
topo do arquivo: essas importações ficam dentro das funções do modo real, para
que o --simular rode sem credenciais, sem cofre e sem rede.
"""

__version__ = "1.0.0"


class Parar(Exception):
    """Erro que encerra o comando sem enviar nada."""

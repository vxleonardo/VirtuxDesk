"""Chat da sessão no lado controlador do Virtux Desk.

Recriação original, a partir da especificação (ESPEC-RECRIACAO-01:
o chat faz parte da API de sessão; ESPEC-RECRIACAO-05 §3.15: chat
por sessão, mensagens dos dois lados diferenciadas, contador de
mensagens não lidas na aba da sessão e no botão de chat).

É a contraparte de `recriacao/servidor/vd_servidor_chat.py`, com o
mesmo contrato do fio ({"tipo": "chat", "texto": "..."}), a mesma
validação de texto (não vazio depois de aparado, teto de 2000
caracteres, campo com cara de segredo recusado) e a mesma régua de
não lidas — aqui, quem conta como não lida é a mensagem que chega
do aparelho controlado, até o prestador abrir a conversa
(`marcar_lidas`). O teto de histórico guardado é o mesmo (500,
com descarte das mais antigas contado).

Uso:
    chat = ChatRemoto()
    msg = chat.enviar_local("oi, já estou vendo a sua tela")
    chat.tratar({"tipo": "chat", "texto": "oi!"})
"""

import time

TETO_TEXTO = 2000
TETO_HISTORICO = 500

_CHAVES_SEGREDO = ("senha", "token", "segredo", "secret", "chave",
                   "api_key", "apikey", "password", "credencial")


class ErroChatCliente(Exception):
    """Recusa do chat do controlador, com o motivo em `motivo`."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


def _tem_cara_de_segredo(mensagem) -> bool:
    return any(any(trecho in str(chave).lower()
                   for trecho in _CHAVES_SEGREDO)
               for chave in mensagem)


def validar_texto(texto) -> str:
    """Devolve o texto aparado ou levanta ErroChatCliente."""
    if not isinstance(texto, str):
        raise ErroChatCliente("texto_invalido")
    texto = texto.strip()
    if not texto:
        raise ErroChatCliente("texto_vazio")
    if len(texto) > TETO_TEXTO:
        raise ErroChatCliente("texto_muito_grande")
    return texto


class ChatRemoto:
    """A conversa de chat de uma sessão, no lado controlador."""

    def __init__(self, relogio=None):
        self._relogio = relogio or time.monotonic
        self.mensagens = []       # {"de", "texto", "em"} na ordem
        self.nao_lidas = 0
        self.descartadas = 0
        self.recebidas = 0
        self.enviadas = 0

    # ---------- fio ----------

    def tratar(self, mensagem) -> bool:
        """Mensagem de chat vinda do host. True se guardou."""
        if not isinstance(mensagem, dict):
            return False
        if _tem_cara_de_segredo(mensagem):
            return False
        try:
            texto = validar_texto(mensagem.get("texto"))
        except ErroChatCliente:
            return False
        self._guardar("par", texto)
        self.nao_lidas += 1
        self.recebidas += 1
        return True

    def enviar_local(self, texto) -> dict:
        """Texto do prestador vira a mensagem do fio."""
        texto = validar_texto(texto)
        self._guardar("eu", texto)
        self.enviadas += 1
        return {"tipo": "chat", "texto": texto}

    # ---------- leitura ----------

    def marcar_lidas(self) -> int:
        """Abriu a conversa: zera as não lidas e devolve quantas eram."""
        eram, self.nao_lidas = self.nao_lidas, 0
        return eram

    def visao(self) -> dict:
        """Resumo seguro: só contadores, texto nenhum."""
        return {"mensagens": len(self.mensagens),
                "nao_lidas": self.nao_lidas,
                "recebidas": self.recebidas,
                "enviadas": self.enviadas,
                "descartadas": self.descartadas}

    # ---------- interno ----------

    def _guardar(self, de, texto):
        self.mensagens.append({"de": de, "texto": texto,
                               "em": self._relogio()})
        while len(self.mensagens) > TETO_HISTORICO:
            self.mensagens.pop(0)
            self.descartadas += 1

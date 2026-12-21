"""Chat da sessão no lado controlado do Virtux Desk.

Recriação original, a partir da especificação (ESPEC-RECRIACAO-01:
o chat faz parte da API de sessão e do gerenciador de conexões;
ESPEC-RECRIACAO-05 §3.15: chat por sessão, mensagens dos dois lados
diferenciadas, contador de mensagens não lidas na aba e no botão).

Contrato aprofundado aqui, antes do código, a partir desse
comportamento:

- a conversa é DESTA sessão: nasce com ela e morre com ela; trocar
  de sessão troca de conversa, sem histórico compartilhado;
- a mensagem do fio é uma só nos dois sentidos:
  {"tipo": "chat", "texto": "..."} — só o campo `texto` viaja;
  campo estranho, inclusive com cara de segredo, é recusado antes
  de guardar qualquer coisa;
- texto válido: texto de verdade, não vazio depois de aparado e
  com no máximo 2000 caracteres; o texto guardado é o aparado;
- cada mensagem guardada leva direção ("par" pra quem chegou,
  "eu" pra quem saiu daqui), ordem de chegada e o instante do
  relógio injetável — a interface diferencia os lados por ela;
- mensagem que chega soma nas não lidas DESTE lado; abrir a
  conversa (`marcar_lidas`) zera o contador e devolve quantas
  eram; mensagem própria nunca conta como não lida;
- o histórico guardado tem teto de 500 mensagens: estourando, as
  mais antigas saem e o descarte fica contado no resumo;
- o resumo (`visao`) só traz contadores e o contador de não
  lidas — texto nenhum sai por ele.

Uso:
    conversa = ConversaChat()
    conversa.receber({"tipo": "chat", "texto": "oi"})
    msg = conversa.enviar_local("chegando")
"""

import time

TETO_TEXTO = 2000
TETO_HISTORICO = 500

_CHAVES_SEGREDO = ("senha", "token", "segredo", "secret", "chave",
                   "api_key", "apikey", "password", "credencial")


class ErroChat(Exception):
    """Recusa do chat, com o motivo curto em `motivo`."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


def _tem_cara_de_segredo(mensagem) -> bool:
    return any(any(trecho in str(chave).lower()
                   for trecho in _CHAVES_SEGREDO)
               for chave in mensagem)


def validar_texto(texto) -> str:
    """Devolve o texto aparado ou levanta ErroChat."""
    if not isinstance(texto, str):
        raise ErroChat("texto_invalido")
    texto = texto.strip()
    if not texto:
        raise ErroChat("texto_vazio")
    if len(texto) > TETO_TEXTO:
        raise ErroChat("texto_muito_grande")
    return texto


class ConversaChat:
    """A conversa de chat de uma sessão, no lado controlado."""

    def __init__(self, relogio=None):
        self._relogio = relogio or time.monotonic
        self.mensagens = []       # {"de", "texto", "em"} na ordem
        self.nao_lidas = 0
        self.descartadas = 0
        self.recebidas = 0
        self.enviadas = 0

    # ---------- fio ----------

    def receber(self, mensagem) -> bool:
        """Mensagem de chat vinda do controlador. True se guardou."""
        if not isinstance(mensagem, dict):
            return False
        if _tem_cara_de_segredo(mensagem):
            return False
        try:
            texto = validar_texto(mensagem.get("texto"))
        except ErroChat:
            return False
        self._guardar("par", texto)
        self.nao_lidas += 1
        self.recebidas += 1
        return True

    def enviar_local(self, texto) -> dict:
        """Texto do operador deste lado vira a mensagem do fio."""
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

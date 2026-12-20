# -*- coding: utf-8 -*-
"""Ligação entre o servidor de encontro e o servidor de relé do Virtux Desk.

Código novo e original, escrito a partir da ESPEC-RECRIACAO-02 e da
pendência registrada no README do servidor: o pareamento de relay era
decidido no servidor de encontro, mas quem registrava a sessão no
relé era o integrador, na mão. Esta ligação fecha esse passo:

- `criar_codigo()` delega a criação do código de uso único ao servidor
  de encontro e, quando o endereço público do relé foi informado,
  entrega esse endereço junto da resposta, pra os dois lados saberem
  onde se ligar.
- `entrar()` delega a apresentação do código ao servidor de encontro
  e, só quando o pareamento sai de verdade, registra a sessão no relé
  com os dois lados na ordem (criador, segundo). Código inválido,
  vencido, do próprio aparelho ou com o par fora do ar não registra
  nada no relé.
- Se o registro no relé falhar depois do pareamento (sessão em uso,
  por exemplo), o erro fica visível na resposta e em `ultimo_erro`:
  nada é escondido, e o código não volta — ele já foi consumido pelo
  encontro, como manda a regra de uso único.

O módulo não abre soquete, não guarda segredo e recusa mensagem com
campo de segredo antes de consumir o código. A chave pública do par,
que já faz parte do protocolo do encontro, segue o caminho normal.

Biblioteca padrão apenas.
"""

from __future__ import annotations

__all__ = ["LigacaoReleEncontro", "ErroLigacaoRele"]


try:  # import como módulo vizinho (uso real, dentro da pasta)
    from vd_servidor_rele import ErroRele
except ImportError:  # pragma: no cover - caminho de pacote
    ErroRele = None  # type: ignore


# Nomes de campo que nunca podem aparecer numa mensagem de pareamento.
# "chave_publica" fica de fora de propósito: ela é dado público do
# protocolo, não segredo.
_TRECHOS_SEGREDO = ("senha", "segredo", "token", "api_key", "apikey",
                    "chave_privada", "chaveprivada", "credencial")


class ErroLigacaoRele(Exception):
    """Recusa da ligação, com o motivo em linguagem de protocolo."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


def _tem_segredo(valor) -> bool:
    """True se algum nome de campo, em qualquer nível, cheira a segredo."""
    if isinstance(valor, dict):
        for nome, item in valor.items():
            nome_norm = str(nome).strip().lower()
            if any(t in nome_norm for t in _TRECHOS_SEGREDO):
                return True
            if _tem_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_segredo(item) for item in valor)
    return False


class LigacaoReleEncontro:
    """Cola o pareamento do encontro ao registro de sessão do relé.

    `encontro` é um ServidorEncontro (ou dublê com relay_criar /
    relay_entrar); `rele` é um ServidorRele (ou dublê com
    registrar_sessao / visao / total_sessoes / varrer).
    `endereco_rele` é o endereço público do relé (texto livre, ex.
    "rele.exemplo:21117"); quando presente, vai junto das respostas
    de criação e de pareamento.
    """

    def __init__(self, encontro, rele, endereco_rele=None):
        if encontro is None:
            raise ErroLigacaoRele("encontro_ausente")
        if rele is None:
            raise ErroLigacaoRele("rele_ausente")
        endereco = (endereco_rele or "").strip() if endereco_rele else ""
        if endereco and _tem_segredo({"endereco": endereco}):
            raise ErroLigacaoRele("endereco_invalido")
        self._encontro = encontro
        self._rele = rele
        self._endereco_rele = endereco
        self.ultimo_erro = None
        self.total_pareamentos = 0

    # -- caminho principal atual (§4.4: RequestRelay) ----------------

    def registrar_direto(self, sessao, lado_a, lado_b):
        """Registra a sessão de um RequestRelay no relé, na hora.

        É o pareamento que o ServidorEncontro chama no fluxo atual:
        quem pediu e o alvo, amarrados pelo uuid da sessão. Erro do
        relé (sessão em uso etc.) sobe pro encontro, que recusa o
        RelayResponse com o motivo — nada fica escondido.
        """
        sessao = str(sessao or "")
        lado_a = str(lado_a or "")
        lado_b = str(lado_b or "")
        if not sessao or not lado_a or not lado_b:
            raise ErroLigacaoRele("dados_faltando")
        resultado = self._rele.registrar_sessao(sessao, lado_a, lado_b)
        self.ultimo_erro = None
        self.total_pareamentos += 1
        return resultado

    # -- fluxo antigo do código de 6 caracteres (fora do protocolo) --
    # Mantido só como utilidade interna legada: o caminho principal
    # NÃO passa mais por código curto; relay é RequestRelay (§4.4).

    def criar_codigo(self, aparelho) -> dict:
        """REMOVIDO do protocolo: relay agora é RequestRelay (§4.4)."""
        return {"tipo": "relay_resposta",
                "resultado": "fluxo_removido_use_request_relay"}

    # -- apresentação do código ---------------------------------------

    async def entrar(self, aparelho, mensagem) -> dict:
        """Apresenta o código; pareou de verdade, registra no relé.

        Devolve a resposta do encontro. No pareamento, soma
        `rele_registrado` (True/False); na falha do registro, soma
        também `erro_rele` com o motivo e guarda em `ultimo_erro`.
        Mensagem com campo de segredo é recusada antes de o código
        ser consumido.
        """
        if not isinstance(mensagem, dict):
            return {"tipo": "relay_resposta",
                    "resultado": "mensagem_invalida"}
        if _tem_segredo(mensagem):
            return {"tipo": "relay_resposta",
                    "resultado": "segredo_recusado"}
        if not hasattr(self._encontro, "relay_entrar"):
            return {"tipo": "relay_resposta",
                    "resultado": "fluxo_removido_use_request_relay"}
        resposta = await self._encontro.relay_entrar(aparelho, mensagem)
        if not isinstance(resposta, dict) \
                or resposta.get("tipo") != "relay_pareado":
            return resposta
        sessao = str(resposta.get("sessao") or "")
        criador = str(resposta.get("par") or "")
        segundo = str(getattr(aparelho, "id", "") or "")
        saida = dict(resposta)
        try:
            self._rele.registrar_sessao(sessao, criador, segundo)
        except Exception as exc:  # ErroRele ou dublê equivalente
            motivo = getattr(exc, "motivo", None) or str(exc) \
                or "registro_falhou"
            self.ultimo_erro = str(motivo)
            saida["rele_registrado"] = False
            saida["erro_rele"] = str(motivo)
            return saida
        self.ultimo_erro = None
        self.total_pareamentos += 1
        saida["rele_registrado"] = True
        if self._endereco_rele:
            saida["endereco_rele"] = self._endereco_rele
        return saida

    # -- visão e manutenção, delegadas ao relé -------------------------

    def visao(self, sessao: str) -> dict:
        """Retrato da sessão no relé (só contadores, sem conteúdo)."""
        return self._rele.visao(sessao)

    def total_sessoes(self) -> int:
        return int(self._rele.total_sessoes())

    def varrer(self) -> int:
        """Encerra no relé as sessões vencidas no prazo de pareamento."""
        return int(self._rele.varrer())

#!/usr/bin/env python3
"""Virtux Desk — monitor de qualidade da sessão, no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: comandos Misc da sessão) e ESPEC-RECRIACAO-05-interface.md
(§3.10: "Exibir monitor de qualidade" no menu de exibição —
sobreposição com dados da conexão —, com a seleção atual vindo
sempre do estado real da sessão).

É o espelho do controlador pra MonitorQualidadeHost do servidor
(recriacao/servidor/vd_servidor_monitor_qualidade.py):
- montar_definicao(visivel) monta {"tipo":
  "monitor_qualidade_definir", "visivel": ...} com booleano de
  verdade (outro valor levanta ValueError);
- montar_pedido() monta {"tipo": "monitor_qualidade_pedir"} pra
  pedir dados frescos com o monitor visível;
- marcar_definicao()/marcar_pedido() registram que o pedido saiu,
  sem fingir que já vale;
- tratar(msg) consome a confirmação {"tipo":
  "monitor_qualidade_estado", "visivel": ..., "dados": ...} e só
  então o estado local muda — é esse estado confirmado, com os
  dados que o host mandou, que a sobreposição mostra.

Regras de falha fechada: confirmação fora da forma (tipo errado,
campo faltando ou extra, visivel não booleano, dados fora das
faixas ou com campo desconhecido/de segredo, dados presentes com
o monitor desligado) é recusada e o estado não muda; fechar a
sessão limpa o pendente e volta o monitor pro não confirmado
(monitor de qualidade morre com a sessão), mantendo os totais.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_DADOS = ("atraso_ms", "fps", "taxa_kbps", "codec",
                 "largura", "altura")
CODECS = ("VP8", "VP9", "AV1", "H264", "H265")


def _tem_segredo(valor):
    if isinstance(valor, dict):
        for chave, item in valor.items():
            nome = str(chave).lower()
            if any(s in nome for s in _CAMPOS_SEGREDO):
                return True
            if _tem_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_segredo(item) for item in valor)
    return False


def _dados_validos(dados):
    if dados is None:
        return True
    if not isinstance(dados, dict) or _tem_segredo(dados) or not dados:
        return False
    if any(c not in _CAMPOS_DADOS for c in dados):
        return False
    if "atraso_ms" in dados:
        v = dados["atraso_ms"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or v < 0:
            return False
    if "fps" in dados:
        v = dados["fps"]
        if isinstance(v, bool) or not isinstance(v, int) \
                or not (0 <= v <= 240):
            return False
    if "taxa_kbps" in dados:
        v = dados["taxa_kbps"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or v < 0:
            return False
    if "codec" in dados:
        v = dados["codec"]
        if v is not None and v not in CODECS:
            return False
    for campo in ("largura", "altura"):
        if campo in dados:
            v = dados[campo]
            if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
                return False
    return True


class MonitorQualidadeRemoto:
    """Estado local (confirmado pelo host) do monitor de
    qualidade da sessão."""

    def __init__(self):
        self.visivel = None  # None = host ainda não confirmou
        self.dados = None
        self.pedido_pendente = False
        self.confirmadas = 0
        self.recusas = 0

    def montar_definicao(self, visivel):
        """Monta a definição; visivel booleano de verdade —
        outro valor levanta ValueError."""
        if not isinstance(visivel, bool):
            raise ValueError("visivel_invalido")
        return {"tipo": "monitor_qualidade_definir",
                "visivel": visivel}

    def montar_pedido(self):
        """Monta o pedido de dados frescos do monitor."""
        return {"tipo": "monitor_qualidade_pedir"}

    def marcar_definicao(self):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        self.pedido_pendente = True

    def marcar_pedido(self):
        """Chamada local: a atualização saiu pelo fio."""
        self.pedido_pendente = True

    def tratar(self, msg):
        """Confirmação vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "monitor_qualidade_estado" \
                or not isinstance(msg.get("visivel"), bool) \
                or "dados" not in msg \
                or any(c not in ("tipo", "visivel", "dados")
                       for c in msg) \
                or not _dados_validos(msg.get("dados")) \
                or (msg.get("dados") is not None
                    and not msg.get("visivel")):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.visivel = msg["visivel"]
        self.dados = dict(msg["dados"]) if msg["dados"] else None
        self.pedido_pendente = False
        self.confirmadas += 1
        return {"ok": True, "evento": "confirmado",
                "visivel": self.visivel}

    def encerrar_sessao(self):
        """Sessão fechada: pendente limpa e o monitor volta pro
        não confirmado, sem dados; os totais ficam."""
        self.visivel = None
        self.dados = None
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (com os dados confirmados
        da conexão, que não são segredo)."""
        return {"visivel": self.visivel,
                "dados": dict(self.dados) if self.dados else None,
                "pedido_pendente": self.pedido_pendente,
                "confirmadas": self.confirmadas,
                "recusas": self.recusas}

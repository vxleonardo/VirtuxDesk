#!/usr/bin/env python3
"""Virtux Desk — nota (anotação) da sessão, no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: comandos Misc da sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.9 item 9: "Anotações: abre o
diálogo de nota da sessão, com o texto anterior carregado e envio
ao outro lado").

É o espelho do controlador pra NotaSessaoHost do servidor
(recriacao/servidor/vd_servidor_nota.py):
- montar_pedido_leitura() monta {"tipo": "nota_pedir"}, pra abrir
  o diálogo com o texto anterior carregado;
- montar_envio(texto) monta {"tipo": "nota_sessao", "texto": ...},
  validando o texto localmente antes de sair pelo fio;
- tratar(msg) consome {"tipo": "nota_sessao", "texto": "..."} e só
  então o texto passa a valer pro estado local — o envio marcado
  como pendente nunca finge que o host já gravou.

Regras de falha fechada: resposta fora da forma (tipo errado, texto
que não é texto ou que passa do teto) ou com campo de cara de
segredo é recusada e o estado não muda; fechar a sessão limpa o
pendente e o texto carregado, mantendo os totais pra interface.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
TETO_TEXTO = 4000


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


def texto_valido(texto):
    """Texto de nota aceitável: texto de verdade, até o teto."""
    return isinstance(texto, str) and len(texto) <= TETO_TEXTO


class NotaSessaoRemota:
    """Estado local (confirmado pelo host) da nota da sessão."""

    def __init__(self):
        self.texto = None  # None = host ainda não confirmou nada
        self.pedido_pendente = False
        self.confirmados = 0
        self.recusas = 0

    def montar_pedido_leitura(self):
        """Monta o pedido de leitura da nota anterior, sem extras."""
        return {"tipo": "nota_pedir"}

    def montar_envio(self, texto):
        """Monta o envio da nota; texto inválido levanta ValueError."""
        if not texto_valido(texto):
            raise ValueError("texto_invalido")
        return {"tipo": "nota_sessao", "texto": texto}

    def marcar_pedido(self):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        self.pedido_pendente = True

    def tratar(self, msg):
        """Resposta vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "nota_sessao" \
                or not texto_valido(msg.get("texto")):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.texto = msg["texto"]
        self.pedido_pendente = False
        self.confirmados += 1
        return {"ok": True, "evento": "confirmado",
                "texto": self.texto}

    def encerrar_sessao(self):
        """Sessão fechada: pendente e texto limpam, totais ficam."""
        self.texto = None
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (sem o texto da nota)."""
        return {"tem_nota": bool(self.texto),
                "tamanho": len(self.texto) if self.texto else 0,
                "pedido_pendente": self.pedido_pendente,
                "confirmados": self.confirmados,
                "recusas": self.recusas}

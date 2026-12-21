#!/usr/bin/env python3
"""Virtux Desk — monitor de qualidade da sessão, no host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e traz os comandos menores de
exibição) e ESPEC-RECRIACAO-05-interface.md (§3.10: o menu de
exibição da sessão tem o item "Exibir monitor de qualidade" —
sobreposição com dados da conexão — e a seleção atual vem sempre
do estado real da sessão).

Por que este módulo existe: a opção morava só no menu de exibição
do controlador — nenhum tipo da sessão levava a escolha pelo fio
(a auditoria conferiu: monitor_qualidade_definir e
monitor_qualidade_estado não apareciam em nenhum dos dois
núcleos), então a sobreposição ou não aparecia, ou mostrava dados
inventados pela tela, sem nada do host. Este módulo é a fronteira
dessa definição no host: quem liga a sobreposição é o host, e os
dados exibidos são a foto real da conexão que o provedor de dados
da sessão entrega (atraso, FPS, taxa, codec e tamanho do quadro).

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "monitor_qualidade_definir",
  "visivel": ...} com visivel booleano de verdade; campo
  desconhecido recusa o pedido inteiro;
- atualização pedida: {"tipo": "monitor_qualidade_pedir"} — só
  vale com o monitor visível; devolve um estado novo com dados
  frescos do provedor;
- resposta do host: {"tipo": "monitor_qualidade_estado",
  "visivel": ..., "dados": {...} ou None} — só sai depois que o
  backend aceitou a definição e, ao ligar, depois que o provedor
  entregou dados válidos; desligado, dados é sempre None.

A aplicação é delegada a um backend injetável (quem mostra/esconde
a sobreposição no host); sem backend, vale o backend simulado
honesto, que apenas guarda a definição em memória e declara isso
na visão. Os dados vêm de um provedor injetável
provedor_dados() -> dict; sem provedor, dados sai None (a
sobreposição liga, mas o host declara que não tem a foto).

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa sem tocar
  no backend nem no provedor;
- valor que não é booleano de verdade recusa sem mudar o estado;
- dados do provedor fora da forma (campo desconhecido, tipo
  errado, valor fora da faixa) recusam a ligação sem mudar o
  estado vigente — dado inventado nunca vai pro fio;
- backend ou provedor que levanta, ou backend que devolve falso,
  recusa sem mudar o estado vigente;
- encerrar a sessão esconde o monitor: a sobreposição morre com
  a sessão.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = ("tipo", "visivel")
_CAMPOS_DADOS = ("atraso_ms", "fps", "taxa_kbps", "codec",
                 "largura", "altura")
CODECS = ("VP8", "VP9", "AV1", "H264", "H265")
PADRAO_VISIVEL = False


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


def validar_dados(dados):
    """Foto da conexão vinda do provedor; devolve dict limpo
    ou None se qualquer campo estiver fora da forma."""
    if dados is None:
        return None
    if not isinstance(dados, dict) or _tem_segredo(dados):
        return None
    if not dados:
        return None
    if any(c not in _CAMPOS_DADOS for c in dados):
        return None
    limpo = {}
    if "atraso_ms" in dados:
        v = dados["atraso_ms"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or v < 0:
            return None
        limpo["atraso_ms"] = v
    if "fps" in dados:
        v = dados["fps"]
        if isinstance(v, bool) or not isinstance(v, int) \
                or not (0 <= v <= 240):
            return None
        limpo["fps"] = v
    if "taxa_kbps" in dados:
        v = dados["taxa_kbps"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or v < 0:
            return None
        limpo["taxa_kbps"] = v
    if "codec" in dados:
        v = dados["codec"]
        if v is not None and v not in CODECS:
            return None
        limpo["codec"] = v
    for campo in ("largura", "altura"):
        if campo in dados:
            v = dados[campo]
            if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
                return None
            limpo[campo] = v
    return limpo


class BackendMonitorSimulado:
    """Backend de referência: guarda em memória, sem efeito real."""

    simulado = True

    def __init__(self):
        self.aplicadas = []

    def aplicar(self, visivel):
        self.aplicadas.append({"visivel": visivel})
        return True


class MonitorQualidadeHost:
    """Monitor de qualidade (sobreposição) de uma sessão, no host."""

    def __init__(self, backend=None, provedor_dados=None):
        self.backend = backend if backend is not None \
            else BackendMonitorSimulado()
        self.provedor_dados = provedor_dados
        self.visivel = PADRAO_VISIVEL
        self.dados = None
        self.definicoes = 0
        self.atualizacoes = 0
        self.recusas = 0

    def _foto(self):
        """Dados frescos do provedor, validados; (ok, dados)."""
        if self.provedor_dados is None:
            return True, None
        try:
            brutos = self.provedor_dados()
        except Exception:
            return False, None
        if brutos is None:
            return True, None
        dados = validar_dados(brutos)
        if dados is None:
            return False, None
        return True, dados

    def _estado(self):
        return [{"tipo": "monitor_qualidade_estado",
                 "visivel": self.visivel,
                 "dados": dict(self.dados) if self.dados else None}]

    def receber(self, msg):
        """Definição vinda do controlador; devolve [resposta]
        ou None recusando sem mudar o estado vigente."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "monitor_qualidade_definir":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        if not isinstance(msg.get("visivel"), bool):
            self.recusas += 1
            return None
        visivel = msg["visivel"]
        dados = None
        if visivel:
            ok, dados = self._foto()
            if not ok:
                self.recusas += 1
                return None
        try:
            aceitou = self.backend.aplicar(visivel)
        except Exception:
            self.recusas += 1
            return None
        if aceitou is not True:
            self.recusas += 1
            return None
        self.visivel = visivel
        self.dados = dados if visivel else None
        self.definicoes += 1
        return self._estado()

    def receber_pedido(self, msg):
        """Atualização pedida pelo controlador: só com o monitor
        visível; devolve [estado com dados frescos] ou None."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "monitor_qualidade_pedir":
            self.recusas += 1
            return None
        if any(campo != "tipo" for campo in msg):
            self.recusas += 1
            return None
        if not self.visivel:
            self.recusas += 1
            return None
        ok, dados = self._foto()
        if not ok:
            self.recusas += 1
            return None
        self.dados = dados
        self.atualizacoes += 1
        return self._estado()

    def encerrar_sessao(self):
        """Fim da sessão: o monitor some e os dados morrem com
        a sessão; nada sai pelo fio."""
        self.visivel = PADRAO_VISIVEL
        self.dados = None
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem os
        dados em si, só se existem)."""
        return {"visivel": self.visivel,
                "tem_dados": self.dados is not None,
                "definicoes": self.definicoes,
                "atualizacoes": self.atualizacoes,
                "recusas": self.recusas,
                "backend_simulado": bool(
                    getattr(self.backend, "simulado", False))}

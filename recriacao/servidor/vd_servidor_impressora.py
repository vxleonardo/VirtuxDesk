#!/usr/bin/env python3
"""Virtux Desk — impressora remota do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e ControlPermissions traz a
permissão de impressora remota) e do comportamento isolado já
especificado em recriacao/extras/vd_impressora.py (trabalho com
título, páginas/cópias dentro de faixas e impressora escolhida).

Até esta rodada, nenhum dos dois núcleos da sessão tratava impressão:
a permissão `impressora` existia em PERMISSOES_TODAS dos dois lados
e o módulo de extras vivia isolado, mas nenhum tipo de mensagem
consumia a permissão — o pedido cairia em tipo_desconhecido no host
e a confirmação não tinha consumidor no controlador. Este módulo é
o lado do host.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "imprimir", "documento":
  "relatorio.pdf", "formato": "pdf", "copias": 1,
  "impressora": "HP do escritório"} — documento é só o nome do
  trabalho (o conteúdo nunca trafega por aqui), formato é um dos
  FORMATOS, copias é inteiro de 1 a 20 e impressora é opcional:
  quando pedida, precisa estar entre as disponíveis do backend;
  sem ela, vale a primeira disponível;
- resposta do host: {"tipo": "impressora_estado",
  "estado": "aceito", "aceito": true, "trabalho": 1,
  "documento": "relatorio.pdf", "formato": "pdf", "copias": 1,
  "impressora": "HP do escritório"} — só sai depois que o backend
  aceitou de verdade; nunca sai um "aceito" de mentira.

Quem imprime é o backend injetável, que declara:
- `suportado` (bool): sem implementação na plataforma, recusa;
- `impressoras` (lista de nomes): impressoras disponíveis no
  aparelho; lista vazia ou ausente = nenhuma disponível, recusa;
- `imprimir(trabalho) -> bool`, com trabalho só com os metadados
  validados (id, documento, formato, copias, impressora).
O padrão é o BackendImpressoraSimulado, que só registra em memória
(dry-run honesto: imprimir de verdade é prova de máquina real, com
o backend de plataforma do aparelho).

Regras de falha fechada:
- campo com cara de segredo ou campo desconhecido, em qualquer
  nível, recusa sem tocar no backend;
- documento vazio ou longo demais, formato fora da lista, copias
  fora da faixa ou não inteiras e impressora pedida fora das
  disponíveis recusam sem mudar nada;
- backend que levanta, devolve falso ou não suporta não aceita
  trabalho nenhum;
- trabalho aceito não se desfaz: tirar a permissão não cancela
  um trabalho já aceito e encerrar a sessão também não — o
  trabalho já está com o backend do aparelho;
- a visão só traz suporte, impressoras disponíveis e contadores:
  nenhum nome ou conteúdo de documento aparece nela.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")

_CAMPOS_PEDIDO = ("tipo", "documento", "formato", "copias",
                  "impressora")

FORMATOS = ("pdf", "texto", "imagem", "bruto")
COPIAS_MIN, COPIAS_MAX = 1, 20
DOCUMENTO_MAX = 120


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


def _documento_valido(valor):
    return isinstance(valor, str) and bool(valor.strip()) \
        and len(valor.strip()) <= DOCUMENTO_MAX


def _copias_validas(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) \
        and COPIAS_MIN <= valor <= COPIAS_MAX


class BackendImpressoraSimulado:
    """Backend de referência: registra o trabalho, não imprime nada."""

    suportado = True
    impressoras = ("Impressora padrão (simulada)",)

    def __init__(self):
        self.chamadas = []

    def imprimir(self, trabalho):
        self.chamadas.append(dict(trabalho))
        return True


class ImpressoraHost:
    """Trabalhos de impressão remota de uma sessão, no lado do host."""

    def __init__(self, backend=None):
        self.backend = backend or BackendImpressoraSimulado()
        self.pedidos = 0
        self.aceitos = 0
        self.recusas = 0
        self._proximo_id = 1
        self._trabalhos = []  # metadados aceitos, sem conteúdo

    @property
    def suportado(self):
        return bool(getattr(self.backend, "suportado", True))

    def _disponiveis(self):
        nomes = getattr(self.backend, "impressoras", None) or []
        return [str(n).strip() for n in nomes
                if isinstance(n, str) and str(n).strip()]

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "imprimir":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        self.pedidos += 1
        documento = msg.get("documento")
        if isinstance(documento, str):
            documento = documento.strip()
        formato = msg.get("formato")
        copias = msg.get("copias", 1)
        if not _documento_valido(documento) \
                or formato not in FORMATOS \
                or not _copias_validas(copias):
            self.recusas += 1
            return None
        disponiveis = self._disponiveis()
        pedida = msg.get("impressora")
        if pedida is not None:
            if not isinstance(pedida, str) \
                    or pedida.strip() not in disponiveis:
                self.recusas += 1
                return None
            escolhida = pedida.strip()
        elif disponiveis:
            escolhida = disponiveis[0]
        else:
            self.recusas += 1
            return None
        if not self.suportado:
            self.recusas += 1
            return None
        trabalho = {"id": self._proximo_id, "documento": documento,
                    "formato": formato, "copias": copias,
                    "impressora": escolhida}
        try:
            ok = self.backend.imprimir(dict(trabalho))
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        self._proximo_id += 1
        self._trabalhos.append(trabalho)
        self.aceitos += 1
        return [{"tipo": "impressora_estado", "estado": "aceito",
                 "aceito": True, "trabalho": trabalho["id"],
                 "documento": documento, "formato": formato,
                 "copias": copias, "impressora": escolhida}]

    def ajustar_permissao(self, tem_permissao):
        """Permissão tirada: trabalho já aceito não se cancela.

        Devolve sempre [] — não há estado pra reverter nem mensagem
        a emitir; pedidos novos já são barrados pela grade da
        sessão antes de chegar aqui."""
        return []

    def encerrar_sessao(self):
        """Fim da sessão: idem — trabalho aceito segue com o backend."""
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões: só suporte,
        impressoras disponíveis e contadores, sem documento."""
        return {"suportado": self.suportado,
                "impressoras": self._disponiveis(),
                "pedidos": self.pedidos, "aceitos": self.aceitos,
                "recusas": self.recusas}

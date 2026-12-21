#!/usr/bin/env python3
"""Virtux Desk — bloquear o computador (tela de bloqueio) no host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão, e bloquear o computador do
host é um dos comandos dele) e
ESPEC-RECRIACAO-05-interface.md (§3.9 item 12: "Bloquear
computador"; §3.10: a opção "Bloquear o computador ao fim da
sessão" do menu de exibição).

Bloquear o computador NÃO é bloquear a entrada local (esse é o
vd_servidor_bloqueio.py, item 13 do menu): aqui o host inteiro vai
pra tela de bloqueio do sistema, e quem está na frente da máquina
precisa digitar a própria senha pra voltar. Por isso o pedido é
deliberado, sem campo extra, e a entrega é delegada a um backend
injetável (o mecanismo de bloqueio do sistema operacional); a
resposta só sai depois que o backend aceita. Sem backend, vale o
backend simulado honesto, que apenas registra o pedido (pra teste
e desenvolvimento) e declara isso na visão.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "bloquear_tela"} — sem campo
  extra nenhum;
- resposta do host: {"tipo": "bloquear_tela", "bloqueada": true}
  — só sai com o backend aceitando o bloqueio;
- com a opção ao_encerrar ligada, o fim da sessão pede o bloqueio
  uma vez (se ainda não bloqueou) e emite a mesma resposta;
- definição da opção pelo controlador (menu de exibição, ESPEC-05
  §3.10): {"tipo": "bloqueio_fim_definir", "ativo": true|false}
  liga ou desliga o ao_encerrar desta sessão; a resposta
  {"tipo": "bloqueio_fim_estado", "ativo": ...} só sai depois que
  a definição vale no host — sem esse caminho, a opção do menu do
  controlador não chegava ao host (só a fábrica local definia).

Regras de falha fechada:
- campo com cara de segredo ou campo desconhecido recusa o pedido;
- backend que levanta exceção ou devolve falso: recusa, e o
  bloqueio não é contado como feito;
- segundo bloqueio na mesma sessão (a tela já está bloqueada):
  recusa sem chamar o backend de novo.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = ("tipo",)
_CAMPOS_DEFINICAO = ("tipo", "ativo")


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


class BackendBloqueioTelaSimulado:
    """Backend de referência: registra, sem tocar no sistema."""

    simulado = True

    def __init__(self):
        self.bloqueios = []

    def bloquear(self):
        self.bloqueios.append(True)
        return True


class BloqueioTelaHost:
    """Bloqueio do computador de uma sessão, no host."""

    def __init__(self, backend=None, ao_encerrar=False):
        self.backend = backend if backend is not None \
            else BackendBloqueioTelaSimulado()
        self.ao_encerrar = ao_encerrar is True
        self.bloqueada = False
        self.bloqueios = 0
        self.pedidos = 0
        self.definicoes = 0
        self.recusas = 0

    def _tentar_bloquear(self):
        try:
            aceitou = self.backend.bloquear()
        except Exception:
            return False
        if aceitou is not True:
            return False
        self.bloqueada = True
        self.bloqueios += 1
        return True

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        self.pedidos += 1
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "bloquear_tela":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        if self.bloqueada:
            self.recusas += 1
            return None
        if not self._tentar_bloquear():
            self.recusas += 1
            return None
        return [{"tipo": "bloquear_tela", "bloqueada": True}]

    def receber_definicao(self, msg):
        """Definição do bloquear-ao-fim pelo controlador;
        devolve [resposta] ou None. Só booleano de verdade vale:
        inteiro ou texto no lugar recusam sem mudar a opção."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "bloqueio_fim_definir":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_DEFINICAO for campo in msg):
            self.recusas += 1
            return None
        if not isinstance(msg.get("ativo"), bool):
            self.recusas += 1
            return None
        self.ao_encerrar = msg["ativo"]
        self.definicoes += 1
        return [{"tipo": "bloqueio_fim_estado",
                 "ativo": self.ao_encerrar}]

    def encerrar_sessao(self):
        """Fim da sessão: com a opção ligada (ESPEC-05 §3.10),
        bloqueia uma vez se ainda não bloqueou e devolve a
        resposta pra emitir; sem a opção, nada sai."""
        if not self.ao_encerrar or self.bloqueada:
            return []
        if not self._tentar_bloquear():
            return []
        return [{"tipo": "bloquear_tela", "bloqueada": True}]

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"bloqueada": self.bloqueada,
                "bloqueios": self.bloqueios,
                "pedidos": self.pedidos,
                "definicoes": self.definicoes,
                "recusas": self.recusas,
                "ao_encerrar": self.ao_encerrar,
                "backend_simulado": bool(
                    getattr(self.backend, "simulado", False))}

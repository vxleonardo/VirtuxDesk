#!/usr/bin/env python3
"""Virtux Desk — permissões atualizadas da sessão, no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: a grade de permissões da sessão, ControlPermissions) e
branding/ESPEC-RECRIACAO-03-sessao-midia.md (§7: no host, quem
controla clipboard, arquivos e gravação é a grade da sessão).

O host pode ajustar a grade no meio da sessão (definir_permissoes
do servidor, na ativa) e avisa o par com {"tipo":
"permissoes_atualizadas", "permissoes": [...]}. Até aqui o cliente
não tratava esse tipo: a grade local ficava a do login pra sempre,
então permissão revogada seguia liberada nas travas locais do
controlador (teclado, clipboard, arquivo, terminal, túnel...) e
permissão concedida no meio da sessão nunca destravava nada.

É o espelho do controlador pra grade do host:
- definir_iniciais(grade) recebe a grade do login, validada e na
  ordem canônica de PERMISSOES_TODAS, sem duplicadas;
- tratar(msg) consome permissoes_atualizadas na mesma régua:
  lista de nomes conhecidos, campo desconhecido ou com cara de
  segredo recusa sem mudar nada; aceita, devolve a grade nova e o
  que foi ganho e perdido nesta atualização;
- a grade daqui é a que o núcleo copia pra si e usa nas travas —
  revogar vale na hora, sem esperar o próximo login.

Fechar a sessão limpa a grade e as últimas diferenças, mantendo
os totais pra interface.
"""

PERMISSOES_TODAS = (
    "teclado", "clipboard", "arquivo", "audio", "camera", "terminal",
    "tunel", "reiniciar", "gravacao", "bloquear_entrada", "impressora",
    "privacidade",
)

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")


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


def _grade_canonica(valores):
    """Lista validada na ordem canônica, ou None se algo não vale."""
    if valores is None or isinstance(valores, (str, bytes)) \
            or not isinstance(valores, (list, tuple, set)):
        return None
    for item in valores:
        if not isinstance(item, str) or item not in PERMISSOES_TODAS:
            return None
    escolhidas = set(valores)
    return [p for p in PERMISSOES_TODAS if p in escolhidas]


class PermissoesRemotas:
    """Grade efetiva da sessão, como o host confirma pro controlador."""

    def __init__(self):
        self.grade = []
        self.atualizacoes = 0
        self.recusas = 0
        self.ultimas_ganhas = []
        self.ultimas_perdidas = []

    def definir_iniciais(self, grade):
        canonica = _grade_canonica(grade)
        if canonica is None:
            raise ValueError("grade_inicial_invalida")
        self.grade = canonica
        self.ultimas_ganhas = []
        self.ultimas_perdidas = []
        return list(self.grade)

    def tratar(self, msg):
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "permissoes_atualizadas" \
                or any(c not in ("tipo", "permissoes") for c in msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        canonica = _grade_canonica(msg.get("permissoes"))
        if canonica is None:
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        ganhas = [p for p in canonica if p not in self.grade]
        perdidas = [p for p in self.grade if p not in canonica]
        self.grade = canonica
        self.ultimas_ganhas = ganhas
        self.ultimas_perdidas = perdidas
        self.atualizacoes += 1
        return {"ok": True, "evento": "atualizado",
                "permissoes": list(self.grade),
                "ganhas": ganhas, "perdidas": perdidas}

    def encerrar_sessao(self):
        self.grade = []
        self.ultimas_ganhas = []
        self.ultimas_perdidas = []

    def visao(self):
        return {"permissoes": list(self.grade),
                "atualizacoes": self.atualizacoes,
                "recusas": self.recusas,
                "ultimas_ganhas": list(self.ultimas_ganhas),
                "ultimas_perdidas": list(self.ultimas_perdidas)}

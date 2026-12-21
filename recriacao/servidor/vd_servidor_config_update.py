#!/usr/bin/env python3
"""Virtux Desk — ConfigUpdate do servidor de encontro (lado servidor).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md §3.4 e §5.1: a resposta do
teste de NAT (TestNatResponse) também pode carregar uma ConfigUpdate,
com a lista atualizada de servidores de encontro e um número de série
(serial) — é assim que o servidor reconfigura a frota sem recompilar
o cliente. Sem este módulo, o ServidorEncontro nunca tinha o que
carregar: a nat_resposta saía sempre sem config_update e o cliente,
que já guardava o campo, nunca recebia uma de verdade.

O que este módulo faz:

- `ConfiguracaoEncontro.definir(servidores, serial=None)`: o operador
  define a lista vigente. Cada servidor é um endpoint "host:porta"
  (host sem espaço, porta 1..65535); a lista tem de 1 a 16 itens,
  duplicado é removido mantendo a ordem. O serial só anda pra frente:
  serial informado tem que ser inteiro maior que o vigente; sem
  serial informado, vale vigente + 1. Definição inválida é recusada
  com ValueError de motivo simples e NÃO muda nada do que vigora;
- `atual()`: devolve uma cópia da configuração vigente no formato do
  campo `config_update` ({"servidores": [...], "serial": n}), ou
  None quando o operador nunca definiu uma — sem definição, a
  resposta do teste de NAT segue sem o campo, como antes;
- campo com cara de segredo em qualquer servidor é recusado;
- `resumo()` traz só contadores e o serial: nenhum endereço sai daqui.

O que ele NÃO faz: não persiste em arquivo, não abre soquete e não
decide quando enviar — quem anexa o campo à nat_resposta é o
ServidorEncontro, no testar_nat com resultado ok.

Uso (dentro do ServidorEncontro):
    config = ConfiguracaoEncontro()
    config.definir(["encontro.exemplo:21116", "encontro2.exemplo:21116"])
    config.atual()
    # {"servidores": ["encontro.exemplo:21116",
    #                  "encontro2.exemplo:21116"], "serial": 1}
"""

_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret",
                   "api_key", "apikey", "credencial")

MAX_SERVIDORES = 16


def _tem_cara_de_segredo(texto):
    minusculo = str(texto).lower()
    return any(trecho in minusculo for trecho in _CAMPOS_SEGREDO)


def _endpoint_valido(valor):
    """'host:porta' simples: host não vazio sem espaço, porta 1..65535."""
    if not isinstance(valor, str) or " " in valor:
        return False
    host, sep, porta = valor.rpartition(":")
    if not sep or not host or not porta.isdigit():
        return False
    return 1 <= int(porta) <= 65535


def _normalizar_servidores(servidores):
    """Valida e deduplica a lista; devolve a lista limpa ou None."""
    if isinstance(servidores, (str, bytes)) or \
            not isinstance(servidores, (list, tuple)):
        return None
    if not 1 <= len(servidores) <= MAX_SERVIDORES:
        return None
    limpos = []
    for item in servidores:
        if not _endpoint_valido(item) or _tem_cara_de_segredo(item):
            return None
        if item not in limpos:
            limpos.append(item)
    return limpos or None


class ConfiguracaoEncontro:
    """Lista de servidores de encontro vigente, com serial crescente."""

    def __init__(self, servidores=None, serial=0):
        if isinstance(serial, bool) or not isinstance(serial, int) \
                or serial < 0:
            raise ValueError("serial fora da faixa (inteiro >= 0)")
        self._serial = serial
        self._servidores = None
        self.definicoes = 0
        self.recusadas = 0
        if servidores is not None:
            self.definir(servidores, serial=serial if serial > 0 else None)

    def definir(self, servidores, serial=None):
        """Define a lista vigente; devolve a configuração normalizada.

        Recusa (ValueError com motivo simples, sem mudar o vigente):
        lista inválida, servidor inválido ou com cara de segredo, e
        serial que não seja inteiro maior que o vigente.
        """
        limpos = _normalizar_servidores(servidores)
        if limpos is None:
            self.recusadas += 1
            raise ValueError("servidores_invalidos")
        if serial is None:
            novo_serial = self._serial + 1
        else:
            if isinstance(serial, bool) or not isinstance(serial, int) \
                    or serial <= self._serial:
                self.recusadas += 1
                raise ValueError("serial_nao_avanca")
            novo_serial = serial
        self._servidores = limpos
        self._serial = novo_serial
        self.definicoes += 1
        return self.atual()

    def atual(self):
        """Cópia da configuração vigente, ou None se nunca definida."""
        if self._servidores is None:
            return None
        return {"servidores": list(self._servidores),
                "serial": self._serial}

    def resumo(self):
        """Só contadores e o serial: nenhum endereço sai daqui."""
        return {"serial": self._serial,
                "servidores": len(self._servidores or []),
                "definida": self._servidores is not None,
                "definicoes": self.definicoes,
                "recusadas": self.recusadas}

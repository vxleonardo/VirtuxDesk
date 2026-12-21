#!/usr/bin/env python3
"""Virtux Desk — ConfigUpdate do encontro (lado do cliente).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md §3.4 e §5.1: a resposta do
teste de NAT pode carregar uma ConfigUpdate com a lista atualizada de
servidores de encontro e um número de série (serial). É por ela que o
servidor reconfigura a frota sem recompilar o cliente.

Antes deste módulo, o ClienteEncontro guardava o campo cru, do jeito
que viesse: uma resposta velha ou forjada com serial menor trocava a
lista de servidores por uma antiga (ou qualquer), sem conferência
nenhuma. Aqui a regra é fechada:

- `ValidadorConfigUpdate.aplicar(config)`: aceita só um dict com os
  campos `servidores` e `serial` (campo desconhecido ou com cara de
  segredo recusa); `serial` tem que ser inteiro (bool não vale) MAIOR
  que o último aplicado — serial igual ou menor é resposta velha e é
  ignorado com motivo `serial_antigo`; `servidores` é uma lista de 1
  a 16 endpoints "host:porta" válidos, deduplicada mantendo a ordem;
- aplicar com sucesso guarda a cópia normalizada e avança o serial;
  recusa não muda nada do que vigora;
- `atual()` devolve cópia do que vigora (ou None) e `resumo()` traz
  só contadores e o serial, sem endereço nenhum.

Quem usa é o ClienteEncontro, na resposta do teste de NAT: só entra
em `config_update` o que este validador aceitou.

Uso:
    validador = ValidadorConfigUpdate()
    ok, motivo, config = validador.aplicar(
        {"servidores": ["encontro.exemplo:21116"], "serial": 3})
    # (True, "ok", {"servidores": [...], "serial": 3})
"""

_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret",
                   "api_key", "apikey", "credencial")

MAX_SERVIDORES = 16
_CAMPOS_CONHECIDOS = ("servidores", "serial")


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


class ValidadorConfigUpdate:
    """Aceita ConfigUpdate só com serial crescente e lista válida."""

    def __init__(self, serial_atual=0):
        if isinstance(serial_atual, bool) \
                or not isinstance(serial_atual, int) or serial_atual < 0:
            raise ValueError("serial_atual fora da faixa (inteiro >= 0)")
        self._serial = serial_atual
        self._atual = None
        self.aplicadas = 0
        self.recusadas = 0

    def aplicar(self, config):
        """Confere e, se valer, guarda a ConfigUpdate recebida.

        Devolve (True, "ok", cópia normalizada) ou (False, motivo,
        None) sem mudar o que vigora.
        """
        def recusar(motivo):
            self.recusadas += 1
            return (False, motivo, None)

        if not isinstance(config, dict):
            return recusar("config_invalida")
        for campo in config:
            if _tem_cara_de_segredo(campo):
                return recusar("campo_com_segredo")
            if campo not in _CAMPOS_CONHECIDOS:
                return recusar("campo_desconhecido")
        serial = config.get("serial")
        if isinstance(serial, bool) or not isinstance(serial, int):
            return recusar("serial_invalido")
        if serial <= self._serial:
            return recusar("serial_antigo")
        servidores = config.get("servidores")
        if isinstance(servidores, (str, bytes)) or \
                not isinstance(servidores, (list, tuple)) \
                or not 1 <= len(servidores) <= MAX_SERVIDORES:
            return recusar("servidores_invalidos")
        limpos = []
        for item in servidores:
            if not _endpoint_valido(item) or _tem_cara_de_segredo(item):
                return recusar("servidores_invalidos")
            if item not in limpos:
                limpos.append(item)
        if not limpos:
            return recusar("servidores_invalidos")
        self._atual = {"servidores": limpos, "serial": serial}
        self._serial = serial
        self.aplicadas += 1
        return (True, "ok", self.atual())

    def atual(self):
        """Cópia da última ConfigUpdate aceita, ou None."""
        if self._atual is None:
            return None
        return {"servidores": list(self._atual["servidores"]),
                "serial": self._atual["serial"]}

    def resumo(self):
        """Só contadores e o serial: nenhum endereço sai daqui."""
        return {"serial": self._serial,
                "aplicadas": self.aplicadas,
                "recusadas": self.recusadas}

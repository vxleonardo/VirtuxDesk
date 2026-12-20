#!/usr/bin/env python3
"""Virtux Desk — ofertas de relé do servidor de encontro.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md §4.4: no desenho estudado, o
mediador (servidor de encontro) só aceita pedido de relay que nomeie
um servidor de relay que ele mesmo tenha oferecido recentemente, com
janela de validade registrada em memória. É essa trava que impede um
rendezvous comprometido — ou um cliente qualquer inventando endereço —
de desviar a sessão pra um relay qualquer.

O que este módulo faz:

- `OfertasRele.oferecer(endereco)`: registra um relé como oferecido
  pelo mediador, com o instante da oferta. O endereço é normalizado
  pra forma "host:porta" (aceita texto "host:porta", "[ipv6]:porta"
  ou dict {"ip"/"host"/"endereco", "porta"}); host com espaço ou
  caractere estranho e porta fora de 1..65535 são recusados. Oferecer
  de novo renova a janela daquele relé;
- `validar(endereco)`: devolve (True, "", normalizado) só quando o
  relé nomeado foi oferecido e a oferta ainda está dentro da janela
  (padrão 300 s, faixa 10 a 3600). Fora disso devolve o motivo:
  "endereco_invalido", "rele_nao_oferecido" ou "oferta_expirada" —
  e oferta vencida sai da lista na hora da conferência;
- `atuais()`: os relés com oferta viva, na forma normalizada, pra o
  mediador sugerir no pareamento; `esquecer(endereco)` tira um relé
  das ofertas (relé caiu, saiu da configuração); `varrer()` apaga as
  ofertas vencidas e devolve quantas eram;
- `resumo()` traz só contadores (ofertas vivas, aceites, recusas e
  expiradas): endereço de relé não vai pra log por aqui;
- campo com cara de segredo (chave tipo token/senha/chave/api_key num
  dict de endereço) é recusado com "segredo_recusado", sem registrar
  nada: endereço de relé é dado público de configuração, nunca segredo.

O que ele NÃO faz: não abre soquete, não pareia sessão (quem pareia é
o ServidorEncontro, que consulta este módulo no relay_criar) e não
decide qual relé sugerir quando há vários — devolve a lista viva e a
escolha é de quem monta o servidor.

Uso (dentro do ServidorEncontro):
    ofertas = OfertasRele(janela=300.0)
    ofertas.oferecer("relay.exemplo:21117")
    ok, motivo, normalizado = ofertas.validar("relay.exemplo:21117")
"""

from __future__ import annotations

import re
import time

__all__ = ["ErroOfertaRele", "OfertasRele", "normalizar_endereco_rele"]


class ErroOfertaRele(ValueError):
    """Recusa da oferta/validação, com o motivo em linguagem simples."""


_HOST_OK = re.compile(r"^[A-Za-z0-9._-]+$")
_CHAVES_SEGREDO = ("token", "senha", "chave", "secret", "api_key",
                   "apikey", "password", "credencial", "bearer")


def _tem_cara_de_segredo(chave) -> bool:
    nome = str(chave).lower()
    return any(trecho in nome for trecho in _CHAVES_SEGREDO)


def normalizar_endereco_rele(endereco):
    """Normaliza um endereço de relé pra "host:porta" ou devolve None.

    Aceita texto "host:porta" / "[ipv6]:porta" ou dict com
    ip/host/endereco + porta. Host sai em minúsculas; a porta sai como
    inteiro validado. Qualquer coisa fora disso é None (inválido).
    """
    host = None
    porta = None
    if isinstance(endereco, dict):
        if any(_tem_cara_de_segredo(c) for c in endereco):
            raise ErroOfertaRele("segredo_recusado")
        bruto = endereco.get("endereco")
        if isinstance(bruto, str) and bruto.strip():
            return normalizar_endereco_rele(bruto)
        for campo in ("ip", "host", "nome"):
            valor = endereco.get(campo)
            if isinstance(valor, str) and valor.strip():
                host = valor.strip()
                break
        porta = endereco.get("porta")
    elif isinstance(endereco, str):
        texto = endereco.strip()
        if not texto:
            return None
        if texto.startswith("["):
            fim = texto.find("]")
            if fim < 0 or texto[fim + 1:fim + 2] != ":":
                return None
            host = texto[1:fim]
            porta = texto[fim + 2:]
            if not host or ":" not in host:
                return None
            # IPv6 normalizado segue entre colchetes na forma final.
            try:
                porta_int = int(porta)
            except (TypeError, ValueError):
                return None
            if not 1 <= porta_int <= 65535:
                return None
            return f"[{host.lower()}]:{porta_int}"
        if texto.count(":") != 1:
            return None
        host, porta = texto.rsplit(":", 1)
        host = host.strip()
    else:
        return None
    if not host or not _HOST_OK.match(host):
        return None
    try:
        porta_int = int(porta)
    except (TypeError, ValueError):
        return None
    if not 1 <= porta_int <= 65535:
        return None
    return f"{host.lower()}:{porta_int}"


class OfertasRele:
    """Relés que o mediador ofereceu recentemente, com janela de validade."""

    def __init__(self, janela=300.0, agora=time.monotonic):
        janela = float(janela)
        if not 10.0 <= janela <= 3600.0:
            raise ErroOfertaRele("janela fora da faixa de 10 a 3600 segundos")
        self._janela = janela
        self._agora = agora
        self._ofertas = {}  # normalizado -> instante da oferta
        self._aceites = 0
        self._recusas = 0
        self._expiradas = 0

    @property
    def janela(self):
        return self._janela

    # ---------- ofertas ----------

    def oferecer(self, endereco):
        """Registra (ou renova) a oferta de um relé. Devolve o normalizado."""
        normalizado = normalizar_endereco_rele(endereco)
        if normalizado is None:
            raise ErroOfertaRele("endereco_invalido")
        self._ofertas[normalizado] = self._agora()
        return normalizado

    def oferecer_varios(self, enderecos):
        """Oferece uma lista; devolve os normalizados que entraram."""
        return [self.oferecer(e) for e in (enderecos or [])]

    def esquecer(self, endereco):
        """Tira um relé das ofertas. Devolve True se ele estava lá."""
        try:
            normalizado = normalizar_endereco_rele(endereco)
        except ErroOfertaRele:
            return False
        if normalizado is None:
            return False
        return self._ofertas.pop(normalizado, None) is not None

    # ---------- validação ----------

    def validar(self, endereco):
        """Confere um relé nomeado contra as ofertas vivas.

        Devolve (ok, motivo, normalizado): ok só com oferta dentro da
        janela. Oferta vencida é apagada e conta como expirada.
        """
        try:
            normalizado = normalizar_endereco_rele(endereco)
        except ErroOfertaRele:
            self._recusas += 1
            return (False, "segredo_recusado", None)
        if normalizado is None:
            self._recusas += 1
            return (False, "endereco_invalido", None)
        instante = self._ofertas.get(normalizado)
        if instante is None:
            self._recusas += 1
            return (False, "rele_nao_oferecido", None)
        if self._agora() - instante > self._janela:
            del self._ofertas[normalizado]
            self._expiradas += 1
            self._recusas += 1
            return (False, "oferta_expirada", None)
        self._aceites += 1
        return (True, "", normalizado)

    def aceito(self, endereco):
        """Atalho booleano de validar(), sem contar aceite/recusa de novo."""
        instante = None
        try:
            normalizado = normalizar_endereco_rele(endereco)
        except ErroOfertaRele:
            return False
        if normalizado is None:
            return False
        instante = self._ofertas.get(normalizado)
        return instante is not None and self._agora() - instante <= self._janela

    # ---------- consulta e limpeza ----------

    def atuais(self):
        """Relés com oferta viva, na forma normalizada."""
        agora = self._agora()
        return [end for end, instante in self._ofertas.items()
                if agora - instante <= self._janela]

    def varrer(self):
        """Apaga as ofertas vencidas. Devolve quantas saíram."""
        agora = self._agora()
        vencidas = [end for end, instante in self._ofertas.items()
                    if agora - instante > self._janela]
        for end in vencidas:
            del self._ofertas[end]
        self._expiradas += len(vencidas)
        return len(vencidas)

    def resumo(self):
        """Só contadores: nenhum endereço sai por aqui."""
        return {
            "ofertas_vivas": len(self.atuais()),
            "aceites": self._aceites,
            "recusas": self._recusas,
            "expiradas": self._expiradas,
            "janela_segundos": int(self._janela),
        }

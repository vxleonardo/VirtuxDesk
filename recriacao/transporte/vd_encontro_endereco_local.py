#!/usr/bin/env python3
"""Virtux Desk — resposta de endereço local do lado controlado.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md §4.2 (passo 6) e §5.1
(FetchLocalAddr/LocalAddr): quando o controlador e o controlado estão
na mesma rede local, o servidor de encontro NÃO coordena furo de NAT —
ele avisa o controlado com {"tipo": "pedir_endereco_local", "de":
controlador, "pedido": id, "tipo_conexao": ...} e espera a resposta
{"tipo": "endereco_local", "para": controlador, "pedido": id,
"endereco_local": {"ip": ..., "porta": ...}}, que o servidor valida
(pedido vivo, endereço mesmo local) antes de entregar ao controlador.

O que este módulo faz (lado controlado):

- `receber_pedido(mensagem, meu_id)`: valida o aviso de forma fechada —
  tipo exato, controlador presente e diferente do próprio aparelho,
  identificador de pedido em texto não vazio (até 64), tipo de conexão
  da lista da especificação quando vier, campo desconhecido ou com cara
  de segredo recusado. Pedido novo substitui o pendente (contado);
- `montar_resposta()`: monta a resposta nos campos exatos que o
  servidor espera, com o endereço vindo da fonte injetável (quem sabe o
  IP/porta da escuta direta neste aparelho). O endereço é conferido
  aqui também: só IP privado, loopback ou link-local de verdade
  (RFC 1918, 127/8, 169.254/16, ::1, fe80::/10, fc00::/7) com porta
  de 1 a 65535 — endereço público declarado como local é recusado e
  NADA é respondido, porque atalho de LAN nunca vira redirecionamento
  pra internet. Sem fonte ou sem pedido pendente, falha fechado;
- resposta certa consome o pedido (repetir a resposta sem pedido novo
  é recusado); `esquecer()` apaga o pendente (fim de sessão/queda);
- `resumo()` traz só contadores, sem endereço de ninguém.

O que ele NÃO faz: não abre soquete, não descobre o endereço sozinho
(a fonte é injetável; a descoberta por plataforma é outra peça), não
fala com o servidor (quem envia é o ClienteEncontro, pelo transporte
dele) e não decide direto x relay quando o atalho não fecha.
"""

import ipaddress

_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret",
                   "api_key", "apikey", "credencial")
_CAMPOS_PEDIDO = frozenset({"tipo", "de", "pedido", "tipo_conexao"})
_TIPOS_CONEXAO = frozenset({"sessao", "arquivo", "porta", "rdp",
                            "camera", "terminal"})
_REDES_LOCAIS = tuple(ipaddress.ip_network(rede) for rede in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16",
    "127.0.0.0/8", "169.254.0.0/16",
    "::1/128", "fe80::/10", "fc00::/7",
))


def _tem_cara_de_segredo(mensagem):
    return any(trecho in str(chave).lower()
               for chave in mensagem for trecho in _CAMPOS_SEGREDO)


def _endereco_local_valido(valor):
    """Normaliza {"ip","porta"} ou "ip:porta"; None se não for local."""
    ip = porta = None
    if isinstance(valor, dict):
        ip, porta = valor.get("ip"), valor.get("porta")
    elif isinstance(valor, str):
        ip, _, porta_txt = valor.rpartition(":")
        if porta_txt.isdigit():
            porta = int(porta_txt)
    if not isinstance(ip, str) or not ip or " " in ip:
        return None
    if isinstance(porta, bool) or not isinstance(porta, int):
        return None
    if not 1 <= porta <= 65535:
        return None
    try:
        endereco = ipaddress.ip_address(ip)
    except ValueError:
        return None
    if not any(endereco in rede for rede in _REDES_LOCAIS):
        return None
    return {"ip": ip, "porta": porta}


class RespostaEnderecoLocal:
    """Lado controlado do atalho de mesma rede (FetchLocalAddr)."""

    def __init__(self, fonte=None):
        # fonte: chamável sem argumentos devolvendo {"ip","porta"}
        # ou "ip:porta" — quem sabe o endereço da escuta direta.
        self._fonte = fonte
        self._pendente = None  # {"de":..., "pedido":..., "tipo_conexao":...}
        self._pedidos = 0
        self._respondidos = 0
        self._recusados = 0
        self._substituidos = 0

    def _recusar(self, motivo):
        self._recusados += 1
        return (False, motivo, None)

    def receber_pedido(self, mensagem, meu_id):
        """Valida o aviso do servidor. Devolve (ok, motivo, pedido)."""
        if not isinstance(mensagem, dict):
            return self._recusar("mensagem_invalida")
        if mensagem.get("tipo") != "pedir_endereco_local":
            return self._recusar("tipo_invalido")
        if _tem_cara_de_segredo(mensagem):
            return self._recusar("campo_de_segredo")
        desconhecidos = set(mensagem) - _CAMPOS_PEDIDO
        if desconhecidos:
            return self._recusar("campo_desconhecido")
        controlador = mensagem.get("de")
        if not isinstance(controlador, str) or not controlador.strip():
            return self._recusar("sem_controlador")
        if str(meu_id or "") == controlador:
            return self._recusar("controlador_e_o_proprio")
        pedido = mensagem.get("pedido")
        if not isinstance(pedido, str) or not pedido or len(pedido) > 64:
            return self._recusar("pedido_invalido")
        tipo_conexao = mensagem.get("tipo_conexao", "sessao")
        if tipo_conexao not in _TIPOS_CONEXAO:
            return self._recusar("tipo_conexao_invalido")
        if self._pendente is not None:
            self._substituidos += 1
        self._pendente = {"de": controlador, "pedido": pedido,
                          "tipo_conexao": tipo_conexao}
        self._pedidos += 1
        return (True, None, dict(self._pendente))

    def montar_resposta(self):
        """Monta a resposta pro servidor. Devolve (ok, motivo, resposta)."""
        if self._pendente is None:
            return self._recusar("sem_pedido_pendente")
        if self._fonte is None:
            return self._recusar("fonte_indisponivel")
        try:
            bruto = self._fonte()
        except Exception:
            return self._recusar("fonte_falhou")
        endereco = _endereco_local_valido(bruto)
        if endereco is None:
            return self._recusar("endereco_nao_local")
        resposta = {"tipo": "endereco_local",
                    "para": self._pendente["de"],
                    "pedido": self._pendente["pedido"],
                    "endereco_local": endereco}
        self._pendente = None
        self._respondidos += 1
        return (True, None, resposta)

    def responder(self, mensagem, meu_id):
        """Atalho: valida o pedido e já monta a resposta."""
        ok, motivo, _pedido = self.receber_pedido(mensagem, meu_id)
        if not ok:
            return (False, motivo, None)
        return self.montar_resposta()

    def esquecer(self):
        """Apaga o pedido pendente. Devolve 1 se havia, 0 se não."""
        havia = 1 if self._pendente is not None else 0
        self._pendente = None
        return havia

    def resumo(self):
        """Só contadores: nenhum endereço sai daqui."""
        return {"pedidos": self._pedidos,
                "pendentes": 1 if self._pendente is not None else 0,
                "respondidos": self._respondidos,
                "recusados": self._recusados,
                "substituidos": self._substituidos}

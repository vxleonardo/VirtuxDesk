#!/usr/bin/env python3
"""Virtux Desk — atalho de mesma rede no servidor de encontro.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md §4.2 (passo 6) e §4.3: quando
o controlador e o controlado estão na MESMA rede local, o servidor de
encontro não coordena furo de NAT — ele pede ao controlado o endereço
local dele (FetchLocalAddr no desenho estudado) e entrega esse endereço
ao controlador (LocalAddr), que liga direto pela LAN.

O que este módulo faz:

- `mesma_rede(observado_a, observado_b)`: os dois lados estão na mesma
  rede quando o servidor observou o MESMO endereço IP público nas
  conexões de sinalização dos dois (mesmo NAT/casa). Endereço ausente
  ou inválido nunca é "mesma rede": sem observação, não há atalho;
- `registrar_pedido(controlador_id, alvo_id)`: abre um pedido com
  identificador curto e prazo (padrão 15 s, faixa 1 a 120). Pedido novo
  do mesmo par substitui o anterior. Devolve o identificador que o
  servidor manda ao alvo em `pedir_endereco_local`;
- `responder(alvo_id, mensagem)`: o alvo responde com
  {"para": controlador, "pedido": id, "endereco_local": {"ip": ...,
  "porta": ...}} (a forma "ip:porta" em texto também é aceita). A
  resposta só vale se houver pedido vivo daquele par, com o mesmo
  identificador, e se o endereço for MESMO local: IP privado,
  loopback ou link-local (RFC 1918, 127/8, 169.254/16, ::1, fe80::/10,
  fc00::/7). Endereço público declarado como "local" é recusado —
  atalho de LAN nunca vira redirecionamento pra internet. Pedido
  vencido é recusado e apagado; resposta certa consome o pedido;
- `esquecer(aparelho_id)`: apaga os pedidos que envolvem o aparelho
  (fim de sessão, queda de canal); `resumo()` traz só contadores,
  sem endereço de ninguém;
- campo com cara de segredo na resposta (em qualquer chave) é
  recusado com motivo simples, sem consumir o pedido.

O que ele NÃO faz: não abre soquete nem fala com ninguém (quem avisa
o alvo e quem entrega ao controlador é o ServidorEncontro), não decide
direto x relay quando o atalho não fecha (sem resposta no prazo, quem
chama volta pro furo/relay pelo caminho normal) e não guarda nada em
arquivo: pedido é estado curto de sinalização.

Uso (dentro do ServidorEncontro):
    atalho = AtalhoMesmaRede()
    atalho.mesma_rede(("203.0.113.9", 50001), ("203.0.113.9", 50002))
    # True
    pedido = atalho.registrar_pedido("111111111", "222222222")
    atalho.responder("222222222", {"para": "111111111",
                                   "pedido": pedido,
                                   "endereco_local": {"ip": "192.168.0.20",
                                                      "porta": 21118}})
    # {"resultado": "ok", "controlador": "111111111",
    #  "endereco_local": {"ip": "192.168.0.20", "porta": 21118}}
"""

import ipaddress
import secrets
import time

_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret",
                   "api_key", "apikey", "credencial")

_REDES_LOCAIS = tuple(ipaddress.ip_network(rede) for rede in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16",      # RFC 1918
    "127.0.0.0/8",                                        # loopback
    "169.254.0.0/16",                                     # link-local v4
    "::1/128", "fe80::/10", "fc00::/7",                   # v6 local
))


def _tem_cara_de_segredo(mensagem):
    if not isinstance(mensagem, dict):
        return False
    return any(trecho in str(chave).lower()
               for chave in mensagem for trecho in _CAMPOS_SEGREDO)


def _ip_observado(endereco):
    """(ip, porta) observado -> ip em texto, ou None se inválido."""
    if not isinstance(endereco, (tuple, list)) or len(endereco) != 2:
        return None
    ip = endereco[0]
    if not isinstance(ip, str) or not ip or " " in ip:
        return None
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        return None
    return ip


def _endereco_local_valido(valor):
    """Normaliza o endereço local declarado, ou None se não for local.

    Aceita {"ip": ..., "porta": ...} ou o texto "ip:porta". Só passa
    IP privado, loopback ou link-local, com porta de 1 a 65535.
    """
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
    # Lista explícita de redes locais: is_private do ipaddress também
    # aceita faixas de documentação/reserva, que NÃO são endereço de
    # LAN — atalho só vale pra rede local de verdade.
    if not any(endereco in rede for rede in _REDES_LOCAIS):
        return None
    return {"ip": ip, "porta": porta}


class _Pedido:
    def __init__(self, identificador, controlador_id, alvo_id, expira_em):
        self.identificador = identificador
        self.controlador_id = controlador_id
        self.alvo_id = alvo_id
        self.expira_em = expira_em


class AtalhoMesmaRede:
    """Pedidos de endereço local entre pares na mesma rede."""

    def __init__(self, prazo=15.0, relogio=None):
        prazo = float(prazo)
        if not 1.0 <= prazo <= 120.0:
            raise ValueError("prazo fora da faixa de 1 a 120 segundos")
        self.prazo = prazo
        self._relogio = relogio or time.monotonic
        self._pedidos = {}  # (controlador_id, alvo_id) -> _Pedido
        self._total_pedidos = 0
        self._total_respondidos = 0
        self._total_recusados = 0
        self._total_expirados = 0

    # ---------- detecção ----------

    @staticmethod
    def mesma_rede(observado_a, observado_b):
        """Mesmo IP público observado nos dois lados = mesma rede."""
        ip_a = _ip_observado(observado_a)
        ip_b = _ip_observado(observado_b)
        return ip_a is not None and ip_a == ip_b

    # ---------- pedidos ----------

    def registrar_pedido(self, controlador_id, alvo_id):
        """Abre (ou substitui) o pedido do par e devolve o identificador."""
        controlador_id = str(controlador_id or "")
        alvo_id = str(alvo_id or "")
        if not controlador_id or not alvo_id or controlador_id == alvo_id:
            raise ValueError("pedido precisa de controlador e alvo distintos")
        identificador = secrets.token_hex(8)
        self._pedidos[(controlador_id, alvo_id)] = _Pedido(
            identificador, controlador_id, alvo_id,
            self._relogio() + self.prazo)
        self._total_pedidos += 1
        return identificador

    def _pedido_vivo(self, controlador_id, alvo_id):
        chave = (controlador_id, alvo_id)
        pedido = self._pedidos.get(chave)
        if pedido is None:
            return None
        if self._relogio() > pedido.expira_em:
            del self._pedidos[chave]
            self._total_expirados += 1
            return None
        return pedido

    def responder(self, alvo_id, mensagem):
        """Valida a resposta do alvo. Sucesso consome o pedido."""
        def recusar(motivo):
            self._total_recusados += 1
            return {"resultado": "recusado", "motivo": motivo}

        if not isinstance(mensagem, dict):
            return recusar("mensagem_invalida")
        if _tem_cara_de_segredo(mensagem):
            return recusar("campo_de_segredo")
        controlador_id = str(mensagem.get("para", "") or "")
        pedido = self._pedido_vivo(controlador_id, str(alvo_id or ""))
        if pedido is None:
            return recusar("sem_pedido_vivo")
        if str(mensagem.get("pedido", "") or "") != pedido.identificador:
            return recusar("pedido_nao_confere")
        endereco = _endereco_local_valido(mensagem.get("endereco_local"))
        if endereco is None:
            return recusar("endereco_local_invalido")
        del self._pedidos[(pedido.controlador_id, pedido.alvo_id)]
        self._total_respondidos += 1
        return {"resultado": "ok", "controlador": pedido.controlador_id,
                "endereco_local": endereco}

    def esquecer(self, aparelho_id):
        """Apaga os pedidos que envolvem o aparelho. Devolve quantos."""
        aparelho_id = str(aparelho_id or "")
        chaves = [c for c in self._pedidos if aparelho_id in c]
        for chave in chaves:
            del self._pedidos[chave]
        return len(chaves)

    def resumo(self):
        """Só contadores: nenhum endereço sai daqui."""
        agora = self._relogio()
        pendentes = sum(1 for p in self._pedidos.values()
                        if agora <= p.expira_em)
        return {"pedidos": self._total_pedidos,
                "pendentes": pendentes,
                "respondidos": self._total_respondidos,
                "recusados": self._total_recusados,
                "expirados": self._total_expirados}

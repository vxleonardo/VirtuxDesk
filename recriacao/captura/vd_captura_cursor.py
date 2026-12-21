#!/usr/bin/env python3
"""Virtux Desk — captura do cursor do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3, §4 e §8): o cursor viaja em mensagens separadas do vídeo — forma
e posição — pra o controlador desenhar o cursor local sem esperar o
próximo quadro de vídeo.

Auditoria desta rodada: o lado do cliente já consome esse canal
(`vd_cliente_cursor.CursorRemoto` trata `cursor_forma`, `cursor_usar`,
`cursor_posicao` e `cursor_visivel`), mas nenhum módulo do host
produzia essas mensagens: a captura só entregava quadros de vídeo.
Este módulo é o produtor que faltava, no formato exato do consumidor.

O que este módulo faz:

- lê o estado do cursor por uma fonte injetável (objeto com
  `ler_estado()` ou função) que devolve posição, visibilidade, monitor
  e a forma atual — por nome do sistema ou por pixels BGRA com
  hotspot; sem fonte, falha fechado (`fonte_indisponivel`);
- forma nova sai uma única vez como `cursor_forma`, com identificador
  estável derivado do conteúdo (hash curto dos pixels/dimensões/
  hotspot, ou do nome do sistema); forma já enviada que volta a ser
  a atual sai como `cursor_usar`, sem repetir os pixels;
- o conjunto de formas já enviadas tem limite (`limite_formas`,
  padrão 32, faixa 1..256 — os mesmos valores do consumidor
  `CursorRemoto`): é um cache LRU, usar uma forma a torna recente e,
  ao passar do limite, a forma menos recente é esquecida e contada
  em `resumo()`; se ela voltar a ser a atual, sai de novo como
  `cursor_forma` completa. Sem esse limite dos dois lados iguais,
  o host mandava `cursor_usar` de uma forma que o cliente já tinha
  esquecido e o cliente recusava com `forma_nao_guardada`;
- posição sai como `cursor_posicao` com sequência própria que só
  avança quando posição, monitor ou visibilidade mudam de verdade;
  mudança só de visibilidade sai como `cursor_visivel`;
- na troca de monitor, quem chama pede `reenviar_posicao()` e o
  próximo passo reenvia a posição atual como `cursor_posicao` nova
  (sequência avançada), já no referencial do monitor novo, mesmo
  sem o cursor ter se mexido (ESPEC-03 §8); sem esse reenvio, um
  cursor parado depois da troca nunca era reenviado pelo host e o
  controlador ficava com a posição no referencial do monitor
  anterior até o mouse mexer de novo. Reenvios contados no resumo;
- valida a forma nos mesmos limites do consumidor (dimensões de 1 a
  256, hotspot dentro da forma, pixels BGRA com o tamanho exato,
  nomes do sistema conhecidos) e recusa estado com campo com cara de
  segredo — cursor é imagem e posição, nunca credencial;
- fonte que explode ou devolve estado inválido é contada em
  `resumo()` e não derruba o laço: o passo devolve None e o próximo
  passo tenta de novo.

O que ele NÃO faz: não lê o cursor do sistema operacional (isso é da
fonte injetável de cada plataforma, provada na máquina real), não
desenha nada e não injeta entrada.

Uso:
    cap = CapturaCursorHost(fonte=fonte_da_plataforma)
    for mensagem in cap.passo():
        enviar(mensagem)  # destino: CursorRemoto.tratar, no cliente
"""

import hashlib
from collections import OrderedDict

_LIMITE_PADRAO = 32

FORMAS_DO_SISTEMA = frozenset({
    "seta", "texto", "espera", "mao", "cruz", "mover",
    "redimensionar_horizontal", "redimensionar_vertical",
    "redimensionar_diagonal1", "redimensionar_diagonal2",
    "proibido", "ajuda", "ocupado",
})
_TETO_DIMENSAO = 256
_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial")


def _tem_cara_de_segredo(valor):
    if isinstance(valor, dict):
        for chave, item in valor.items():
            nome = str(chave).lower()
            if any(m in nome for m in _CAMPOS_SEGREDO):
                return True
            if _tem_cara_de_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_cara_de_segredo(i) for i in valor)
    return False


def _inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


class CapturaCursorHost:
    """Produtor das mensagens de cursor do host, por passo de leitura."""

    def __init__(self, fonte=None, limite_formas=_LIMITE_PADRAO):
        if isinstance(limite_formas, bool) \
                or not isinstance(limite_formas, int) \
                or not (1 <= limite_formas <= 256):
            raise ValueError("limite_formas fora da faixa 1..256")
        self._fonte = fonte
        self._limite_formas = limite_formas
        self._formas_enviadas = OrderedDict()  # id -> None, LRU
        self.formas_esquecidas = 0
        self._forma_atual = None
        self._posicao = None  # (x, y, monitor, visivel)
        self._reenvio_pendente = False
        self.reenvios_posicao = 0
        self._sequencia = 0
        self.emitidas = 0
        self.recusadas = {}
        self.ultimo_erro = None

    def _registrar_forma_enviada(self, fid):
        """Marca a forma como enviada/recente e aplica o limite LRU."""
        self._formas_enviadas[fid] = None
        self._formas_enviadas.move_to_end(fid)
        while len(self._formas_enviadas) > self._limite_formas:
            self._formas_enviadas.popitem(last=False)
            self.formas_esquecidas += 1

    def reenviar_posicao(self):
        """Marca a posição atual pra ser reenviada no próximo passo.

        Chamado pela sessão quando o monitor exibido troca
        (ESPEC-03 §8): a posição sai de novo como `cursor_posicao`
        com sequência nova, no referencial que a fonte ler nesse
        passo (o monitor novo), mesmo que nada tenha mudado.
        Pedidos repetidos antes do passo viram um reenvio só."""
        self._reenvio_pendente = True

    def _contar_recusa(self, motivo):
        self.recusadas[motivo] = self.recusadas.get(motivo, 0) + 1
        self.ultimo_erro = motivo
        return []

    def _ler_estado(self):
        fonte = self._fonte
        if fonte is None:
            return None, "fonte_indisponivel"
        ler = getattr(fonte, "ler_estado", None)
        try:
            estado = ler() if callable(ler) else fonte()
        except Exception:
            return None, "fonte_falhou"
        if not isinstance(estado, dict) or _tem_cara_de_segredo(estado):
            return None, "estado_invalido"
        return estado, ""

    def _preparar_forma(self, forma):
        """Valida a forma e devolve (id, mensagem_forma_ou_None, motivo)."""
        if not isinstance(forma, dict) or _tem_cara_de_segredo(forma):
            return None, None, "forma_invalida"
        nome = forma.get("nome")
        if nome is not None:
            if nome not in FORMAS_DO_SISTEMA:
                return None, None, "forma_nome_desconhecido"
            fid = "sistema:" + nome
            if fid in self._formas_enviadas:
                return fid, None, ""
            return fid, {"tipo": "cursor_forma", "id": fid, "nome": nome,
                         "largura": 0, "altura": 0,
                         "hotspot_x": 0, "hotspot_y": 0}, ""
        largura, altura = forma.get("largura"), forma.get("altura")
        if not _inteiro(largura) or not _inteiro(altura):
            return None, None, "forma_dimensao_invalida"
        if not (1 <= largura <= _TETO_DIMENSAO
                and 1 <= altura <= _TETO_DIMENSAO):
            return None, None, "forma_dimensao_fora_da_faixa"
        hx, hy = forma.get("hotspot_x", 0), forma.get("hotspot_y", 0)
        if not _inteiro(hx) or not _inteiro(hy) \
                or not (0 <= hx < largura and 0 <= hy < altura):
            return None, None, "hotspot_fora_da_forma"
        pixels = forma.get("pixels", forma.get("dados"))
        if isinstance(pixels, (bytearray, memoryview)):
            pixels = bytes(pixels)
        if not isinstance(pixels, bytes) \
                or len(pixels) != largura * altura * 4:
            return None, None, "forma_dados_tamanho_errado"
        digest = hashlib.blake2b(
            pixels, digest_size=8).hexdigest()
        fid = f"forma:{largura}x{altura}:{hx},{hy}:{digest}"
        if fid in self._formas_enviadas:
            return fid, None, ""
        return fid, {"tipo": "cursor_forma", "id": fid,
                     "largura": largura, "altura": altura,
                     "hotspot_x": hx, "hotspot_y": hy,
                     "dados_hex": pixels.hex()}, ""

    def passo(self):
        """Lê a fonte uma vez; devolve as mensagens novas (lista)."""
        estado, motivo = self._ler_estado()
        if estado is None:
            return self._contar_recusa(motivo)
        x, y = estado.get("x"), estado.get("y")
        if not _inteiro(x) or not _inteiro(y) or x < 0 or y < 0:
            return self._contar_recusa("posicao_invalida")
        monitor = estado.get("monitor", 0)
        if not _inteiro(monitor) or monitor < 0:
            return self._contar_recusa("monitor_invalido")
        visivel = estado.get("visivel", True)
        if not isinstance(visivel, bool):
            return self._contar_recusa("visibilidade_invalida")
        reenviar = self._reenvio_pendente
        self._reenvio_pendente = False
        mensagens = []
        forma = estado.get("forma")
        if forma is not None:
            fid, msg_forma, motivo = self._preparar_forma(forma)
            if fid is None:
                return self._contar_recusa(motivo)
            if fid != self._forma_atual:
                if msg_forma is not None:
                    mensagens.append(msg_forma)
                    self._registrar_forma_enviada(fid)
                else:
                    mensagens.append({"tipo": "cursor_usar", "id": fid})
                    self._formas_enviadas.move_to_end(fid)
                self._forma_atual = fid
        atual = (x, y, monitor, visivel)
        if self._posicao is None:
            self._sequencia += 1
            mensagens.append({"tipo": "cursor_posicao", "x": x, "y": y,
                              "monitor": monitor, "visivel": visivel,
                              "sequencia": self._sequencia})
            self._posicao = atual
        elif atual != self._posicao:
            if atual[:3] == self._posicao[:3]:
                mensagens.append({"tipo": "cursor_visivel",
                                  "visivel": visivel})
            else:
                self._sequencia += 1
                mensagens.append({"tipo": "cursor_posicao", "x": x,
                                  "y": y, "monitor": monitor,
                                  "visivel": visivel,
                                  "sequencia": self._sequencia})
            self._posicao = atual
        elif reenviar:
            # ESPEC-03 §8: troca de monitor com o cursor parado —
            # reenvia a mesma posição com sequência nova, já no
            # referencial do monitor novo.
            self._sequencia += 1
            mensagens.append({"tipo": "cursor_posicao", "x": x, "y": y,
                              "monitor": monitor, "visivel": visivel,
                              "sequencia": self._sequencia})
            self.reenvios_posicao += 1
        self.emitidas += len(mensagens)
        return mensagens

    def resumo(self):
        return {"emitidas": self.emitidas,
                "limite_formas": self._limite_formas,
                "formas_esquecidas": self.formas_esquecidas,
                "formas_enviadas": len(self._formas_enviadas),
                "forma_atual": self._forma_atual,
                "reenvios_posicao": self.reenvios_posicao,
                "sequencia": self._sequencia,
                "recusadas": dict(self.recusadas),
                "ultimo_erro": self.ultimo_erro}

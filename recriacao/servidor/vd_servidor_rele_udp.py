# -*- coding: utf-8 -*-
"""Transporte UDP do relé de tráfego do Virtux Desk (recriação).

Código novo e original, escrito a partir da ESPEC-RECRIACAO-02 e da
pendência registrada no README do servidor: o núcleo `ServidorRele`
já atendia em TCP; faltava a volta por datagrama.

No desenho original o relé é TCP (porta 21117) e o UDP 21116 é do
encontro. Esta volta é uma extensão da recriação pra redes em que um
datagrama atravessa melhor que uma conexão longa: nenhuma regra do
núcleo é reimplementada aqui.

Como funciona:

- um datagrama carrega UMA mensagem JSON inteira;
- `{"tipo": "apresentar", "sessao": ..., "aparelho": ...}` amarra a
  origem (IP, porta) àquele lado da sessão e anexa um transporte UDP
  ao núcleo; origem que tenta se apresentar como um aparelho já
  amarrado por outra origem é recusada (não sequestra a sessão);
- `{"tipo": "dados", "dados_b64": ...}` só vale vindo da origem
  amarrada: o pacote opaco decodificado é entregue a
  `ServidorRele.encaminhar` e sai como datagrama `dados` pra origem
  amarrada do outro lado — o relé segue cego, só conta;
- `{"tipo": "sair"}` desanexa o lado e encerra a sessão pros dois,
  como a queda da conexão faz no TCP;
- datagrama inválido, acima do teto ou de origem não amarrada é
  contado e descartado, com erro de volta quando dá pra responder,
  sem derrubar o atendimento dos outros;
- campo com cara de segredo em qualquer mensagem é recusado antes
  de tocar o núcleo.

O transporte de datagramas é injetável (objeto com
`enviar(dados, endereco)`); o padrão usa um soquete UDP de verdade.
Biblioteca padrão apenas.
"""

from __future__ import annotations

import base64
import json
import socket
import threading

try:
    from vd_servidor_rele import ErroRele, ServidorRele
except ImportError:  # pragma: no cover
    ErroRele = Exception  # type: ignore
    ServidorRele = None  # type: ignore

__all__ = [
    "TETO_DATAGRAMA_RELE",
    "TransporteUdpRele",
    "ServidorReleUdp",
    "SoqueteUdpReal",
]

TETO_DATAGRAMA_RELE = 65507  # maior datagrama UDP útil (IPv4)
_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret", "api_key", "apikey")


def _tem_segredo(obj) -> bool:
    if isinstance(obj, dict):
        for chave, valor in obj.items():
            nome = str(chave).lower()
            if any(marca in nome for marca in _CAMPOS_SEGREDO):
                return True
            if _tem_segredo(valor):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_tem_segredo(item) for item in obj)
    return False


class TransporteUdpRele:
    """Transporte no contrato do núcleo: enviar(bytes) pro par amarrado."""

    def __init__(self, servidor: "ServidorReleUdp", endereco):
        self._servidor = servidor
        self.endereco = endereco
        self.fechado = False

    def enviar(self, dados: bytes) -> None:
        if self.fechado:
            raise ErroRele("transporte_fechado")
        mensagem = {"tipo": "dados", "dados_b64": base64.b64encode(bytes(dados)).decode("ascii")}
        self._servidor._enviar_json(mensagem, self.endereco)

    def fechar(self) -> None:
        self.fechado = True


class SoqueteUdpReal:
    """Soquete UDP de verdade atrás da injeção; falha fechado ao criar."""

    def __init__(self, host: str = "0.0.0.0", porta: int = 21117):
        self._soquete = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._soquete.bind((host, porta))
        self.porta = self._soquete.getsockname()[1]
        self.fechado = False

    def enviar(self, dados: bytes, endereco) -> None:
        self._soquete.sendto(dados, endereco)

    def receber(self):
        return self._soquete.recvfrom(TETO_DATAGRAMA_RELE)

    def fechar(self) -> None:
        self.fechado = True
        try:
            self._soquete.close()
        except OSError:
            pass


class ServidorReleUdp:
    """Volta UDP em torno do mesmo ServidorRele, sem regra duplicada."""

    def __init__(self, rele, transporte=None, teto: int = TETO_DATAGRAMA_RELE):
        if rele is None:
            raise ValueError("rele_obrigatorio")
        if teto <= 0:
            raise ValueError("teto_precisa_ser_positivo")
        self.rele = rele
        self._transporte = transporte
        self.teto = int(teto)
        self._amarras: dict = {}  # (sessao, aparelho) -> endereco
        self._por_origem: dict = {}  # endereco -> (sessao, aparelho)
        self._transportes: dict = {}  # (sessao, aparelho) -> TransporteUdpRele
        self._trava = threading.Lock()
        self.recebidos = 0
        self.invalidos = 0
        self.acima_do_teto = 0
        self.recusados = 0
        self._rodando = False
        self._fio = None

    # -- envio -------------------------------------------------------

    def _enviar_json(self, mensagem: dict, endereco) -> bool:
        if self._transporte is None:
            return False
        try:
            self._transporte.enviar(json.dumps(mensagem).encode("utf-8"), endereco)
            return True
        except Exception:
            return False

    def _erro(self, endereco, motivo: str) -> None:
        self._enviar_json({"tipo": "erro", "motivo": motivo}, endereco)

    # -- atendimento ---------------------------------------------------

    def receber_datagrama(self, dados: bytes, endereco) -> None:
        """Ponto de entrada único: um datagrama, uma mensagem."""
        self.recebidos += 1
        if len(dados) > self.teto:
            self.acima_do_teto += 1
            self._erro(endereco, "datagrama_muito_grande")
            return
        try:
            mensagem = json.loads(dados.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.invalidos += 1
            self._erro(endereco, "json_invalido")
            return
        if not isinstance(mensagem, dict):
            self.invalidos += 1
            self._erro(endereco, "mensagem_invalida")
            return
        if _tem_segredo(mensagem):
            self.recusados += 1
            self._erro(endereco, "campo_de_segredo_recusado")
            return
        tipo = mensagem.get("tipo")
        if tipo == "apresentar":
            self._apresentar(mensagem, endereco)
        elif tipo == "dados":
            self._dados(mensagem, endereco)
        elif tipo == "sair":
            self._sair(endereco)
        else:
            self.invalidos += 1
            self._erro(endereco, "tipo_desconhecido")

    def _apresentar(self, mensagem: dict, endereco) -> None:
        sessao = str(mensagem.get("sessao", "")).strip()
        aparelho = str(mensagem.get("aparelho", "")).strip()
        if not sessao or not aparelho:
            self.recusados += 1
            self._erro(endereco, "dados_faltando")
            return
        chave = (sessao, aparelho)
        with self._trava:
            origem_atual = self._amarras.get(chave)
            if origem_atual is not None and origem_atual != endereco:
                self.recusados += 1
                self._erro(endereco, "aparelho_ja_amarrado")
                return
            dono = self._por_origem.get(endereco)
            if dono is not None and dono != chave:
                self.recusados += 1
                self._erro(endereco, "origem_ja_amarrada")
                return
            transporte = self._transportes.get(chave)
            if transporte is None:
                transporte = TransporteUdpRele(self, endereco)
                self._transportes[chave] = transporte
            else:
                transporte.endereco = endereco
                transporte.fechado = False
        try:
            self.rele.anexar(sessao, aparelho, transporte)
        except Exception as exc:  # ErroRele do núcleo
            with self._trava:
                self._transportes.pop(chave, None)
            self.recusados += 1
            self._erro(endereco, getattr(exc, "motivo", "apresentacao_recusada"))
            return
        with self._trava:
            self._amarras[chave] = endereco
            self._por_origem[endereco] = chave
        self._enviar_json({"tipo": "apresentado", "sessao": sessao}, endereco)

    def _dados(self, mensagem: dict, endereco) -> None:
        with self._trava:
            chave = self._por_origem.get(endereco)
        if chave is None:
            self.recusados += 1
            self._erro(endereco, "nao_apresentado")
            return
        sessao, aparelho = chave
        bruto = mensagem.get("dados_b64")
        if not isinstance(bruto, str):
            self.invalidos += 1
            self._erro(endereco, "pacote_invalido")
            return
        try:
            pacote = base64.b64decode(bruto.encode("ascii"), validate=True)
        except Exception:
            self.invalidos += 1
            self._erro(endereco, "pacote_invalido")
            return
        try:
            self.rele.encaminhar(sessao, aparelho, pacote)
        except Exception as exc:  # ErroRele do núcleo
            self.recusados += 1
            self._erro(endereco, getattr(exc, "motivo", "repasse_recusado"))

    def _sair(self, endereco) -> None:
        with self._trava:
            chave = self._por_origem.pop(endereco, None)
            if chave is not None:
                self._amarras.pop(chave, None)
                self._transportes.pop(chave, None)
        if chave is None:
            self.recusados += 1
            self._erro(endereco, "nao_apresentado")
            return
        sessao, aparelho = chave
        self.rele.desanexar(sessao, aparelho)

    # -- laço com soquete injetado --------------------------------------

    def atender_um(self) -> bool:
        """Lê um datagrama do transporte e atende. False se fechado."""
        if self._transporte is None or not hasattr(self._transporte, "receber"):
            return False
        try:
            dados, endereco = self._transporte.receber()
        except (OSError, ValueError):
            return False
        self.receber_datagrama(dados, endereco)
        return True

    def iniciar(self) -> None:
        if self._transporte is None:
            self._transporte = SoqueteUdpReal()
        self._rodando = True
        self._fio = threading.Thread(target=self._laco, daemon=True)
        self._fio.start()

    def _laco(self) -> None:
        while self._rodando:
            if not self.atender_um():
                break

    def parar(self) -> None:
        self._rodando = False
        fechar = getattr(self._transporte, "fechar", None)
        if callable(fechar):
            try:
                fechar()
            except Exception:
                pass

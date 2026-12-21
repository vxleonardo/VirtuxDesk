"""Ligação do cliente de encontro ao canal cifrado com o servidor.

Codigo novo e original (metodo REA), escrito a partir do
comportamento descrito na ESPEC-RECRIACAO-02 (secao 4.1, passo 3 e
secao 5.1) e das pecas que ja existiam na recriacao:

- o servidor de encontro, quando tem chave configurada, abre cada
  conexao TCP oferecendo os parametros da troca (`kx_parametros`) e
  so aceita a `kx_troca` como primeira mensagem; dai em diante, tudo
  viaja no envelope lacrado de `vd_encontro_canal_volta`;
- o aparelho tinha as pecas do canal (`vd_encontro_canal`, com o
  `CanalEncontroAparelho`) e o envelope (`vd_encontro_canal_volta`),
  mas o `ClienteEncontro` (`vd_encontro`) nao tinha quem fizesse a
  troca nem quem lacrasse as mensagens dele: ligado a um servidor
  com chave configurada, ele mandaria o registro em claro e a
  conexao seria encerrada com `canal_obrigatorio`.

Este modulo e essa ligacao, um adaptador de transporte:

- `TransporteEncontroCanal(transporte, verificar=...)` senta entre
  o `ClienteEncontro` e o transporte de dicts de verdade: pro
  cliente, ele e o transporte (`enviar`); pro transporte, ele e o
  destino (`receber`), e entrega ao cliente ja aberto;
- com verificador (ou fabrica de canal) configurado, a cifragem e
  esperada: a primeira mensagem que chega tem que ser o
  `kx_parametros` do servidor; a assinatura e conferida pelo
  `CanalEncontroAparelho`, a `kx_troca` sai na hora e a fila de
  mensagens do cliente (o registro, tipicamente) e liberada lacrada,
  na ordem. Mensagem em claro fora da troca, envelope adulterado ou
  parametros com assinatura ruim: nada e entregue ao cliente, nada
  cai pro claro, a ligacao marca `falhou` com o motivo;
- sem verificador nem fabrica, a ligacao roda em claro como o
  encontro sem chave configurada da especificacao — mas se o
  servidor oferecer cifragem (`kx_parametros`) nesse modo, a
  ligacao tambem falha fechada: nao aceita rebaixar em silencio;
- o envelope da volta e JSON e o `ClienteEncontro` trabalha com
  bytes (a chave publica, a chave do parceiro): bytes viram um
  objeto marcado em base64 dentro do envelope e voltam a bytes na
  entrega, sem mudar o contrato do cliente;
- `sinalizacao_caiu()` prepara a ligacao pra conexao nova: o canal
  velho e apagado e a proxima oferta de parametros recomeca a troca;
- `visao()` so traz contadores e a impressao curta do canal: a
  chave nunca aparece.

Somente biblioteca padrao.
"""

from __future__ import annotations

import base64
import os
import sys

try:
    from vd_encontro import ErroEncontro, TransporteEncontro
    from vd_encontro_canal import CanalEncontroAparelho
    from vd_encontro_canal_volta import abrir_mensagem, lacrar_mensagem
except ImportError:  # pragma: no cover - caminho de teste local
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from vd_encontro import ErroEncontro, TransporteEncontro
    from vd_encontro_canal import CanalEncontroAparelho
    from vd_encontro_canal_volta import abrir_mensagem, lacrar_mensagem

__all__ = ["TransporteEncontroCanal"]

_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "chave_privada",
                   "chave_sessao", "api_key", "apikey")

# O envelope lacrado da volta e JSON, mas o ClienteEncontro trabalha
# com bytes de verdade (a chave publica do registro, a chave do
# parceiro na resposta do furo). Pra mensagem atravessar o envelope
# sem mudar o contrato do cliente, bytes viram um objeto marcado em
# base64 na ida e voltam a bytes na entrega.
_MARCA_BYTES = "__bytes_b64__"


def _codificar_valor(valor):
    if isinstance(valor, (bytes, bytearray)):
        return {_MARCA_BYTES: base64.b64encode(bytes(valor)).decode("ascii")}
    if isinstance(valor, dict):
        return {chave: _codificar_valor(item) for chave, item in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_codificar_valor(item) for item in valor]
    return valor


def _decodificar_valor(valor):
    if isinstance(valor, dict):
        if set(valor) == {_MARCA_BYTES} and isinstance(valor[_MARCA_BYTES], str):
            try:
                return base64.b64decode(valor[_MARCA_BYTES].encode("ascii"),
                                         validate=True)
            except ValueError:
                return valor
        return {chave: _decodificar_valor(item) for chave, item in valor.items()}
    if isinstance(valor, list):
        return [_decodificar_valor(item) for item in valor]
    return valor


def _tem_cara_de_segredo(mensagem) -> bool:
    if isinstance(mensagem, dict):
        for chave, valor in mensagem.items():
            nome = str(chave).lower()
            if any(trecho in nome for trecho in _CAMPOS_SEGREDO):
                return True
            if _tem_cara_de_segredo(valor):
                return True
    elif isinstance(mensagem, (list, tuple)):
        return any(_tem_cara_de_segredo(item) for item in mensagem)
    return False


class TransporteEncontroCanal(TransporteEncontro):
    """Adaptador que liga o ClienteEncontro ao canal cifrado.

    Uso tipico::

        ligacao = TransporteEncontroCanal(transporte_real,
                                          verificar=verificar_servidor)
        cliente = ClienteEncontro(ligacao, meu_id=..., ...)
        ligacao.ligar_destino(cliente)
        transporte_real.destino = ligacao   # quem le da rede entrega aqui
        cliente.iniciar()                   # fica na fila ate a troca
        # kx_parametros chega -> troca sai -> registro sai lacrado

    `fabrica_canal` (callable sem argumentos devolvendo um
    CanalEncontroAparelho) substitui a construcao padrao a partir do
    `verificar`, pra teste e pra montagem do programa.
    """

    def __init__(self, transporte, *, verificar=None, fabrica_canal=None,
                 destino=None, teto_fila: int = 100) -> None:
        if transporte is None:
            raise ValueError("a ligacao pede o transporte de verdade")
        if int(teto_fila) < 1:
            raise ValueError("teto da fila precisa ser positivo")
        self._transporte = transporte
        self._verificar = verificar
        self._fabrica_canal = fabrica_canal
        self.destino = destino
        self._teto_fila = int(teto_fila)
        self._espera_cifragem = verificar is not None or fabrica_canal is not None
        self._canal = None
        self._fila: list[dict] = []
        self.estado = "claro" if not self._espera_cifragem else "aguardando_parametros"
        self.motivo_falha = ""
        self.enviadas_lacradas = 0
        self.recebidas_lacradas = 0
        self.enviadas_claro = 0
        self.recebidas_claro = 0
        self.recusadas = 0

    # -- destino e estado -------------------------------------------

    def ligar_destino(self, destino) -> None:
        """Liga quem recebe as mensagens abertas (o ClienteEncontro)."""
        self.destino = destino

    @property
    def estabelecido(self) -> bool:
        return self.estado == "estabelecido"

    def _falhar(self, motivo: str) -> None:
        self.estado = "falhou"
        self.motivo_falha = motivo
        self.recusadas += 1
        if self._canal is not None:
            self._canal.encerrar()
            self._canal = None
        self._fila = []

    # -- saida: o ClienteEncontro chama enviar() ---------------------

    def enviar(self, mensagem: dict) -> None:
        if self.estado == "encerrado":
            raise ErroEncontro("ligacao do encontro encerrada")
        if self.estado == "falhou":
            raise ErroEncontro(
                f"ligacao do encontro falhou: {self.motivo_falha}")
        if not self._espera_cifragem:
            self._transporte.enviar(mensagem)
            self.enviadas_claro += 1
            return
        if _tem_cara_de_segredo(mensagem):
            # A conferencia da fila so aconteceria na liberacao; o
            # segredo e recusado ja na entrada, como no lacre.
            raise ValueError("mensagem com campo de segredo recusada")
        if self.estabelecido:
            envelope = lacrar_mensagem(self._canal, _codificar_valor(mensagem))
            self._transporte.enviar(envelope)
            self.enviadas_lacradas += 1
            return
        # Troca ainda nao fechou: a mensagem espera na fila, na ordem,
        # e sai lacrada assim que o canal estabelecer. Nada sai em
        # claro quando a cifragem foi configurada.
        if len(self._fila) >= self._teto_fila:
            raise ErroEncontro("fila da ligacao do encontro cheia")
        self._fila.append(dict(mensagem))

    def _liberar_fila(self) -> None:
        fila, self._fila = self._fila, []
        for mensagem in fila:
            envelope = lacrar_mensagem(self._canal, _codificar_valor(mensagem))
            self._transporte.enviar(envelope)
            self.enviadas_lacradas += 1

    # -- entrada: o transporte chama receber() ------------------------

    def receber(self, mensagem: dict) -> None:
        if self.estado == "encerrado":
            return
        if not isinstance(mensagem, dict):
            if self._espera_cifragem:
                self._falhar("mensagem de entrada nao e um objeto")
            return
        tipo = mensagem.get("tipo")
        if tipo == "kx_parametros":
            self._ao_parametros(mensagem)
            return
        if self.estado == "falhou":
            self.recusadas += 1
            return
        if self._espera_cifragem:
            if not self.estabelecido:
                # Com cifragem configurada, a primeira coisa que pode
                # chegar e a oferta de parametros; qualquer outra
                # mensagem (em claro ou lacrada sem canal) e recusada.
                self._falhar("mensagem recebida antes da troca de chaves")
                return
            if tipo != "lacrado":
                self._falhar("mensagem em claro depois da troca de chaves")
                return
            try:
                aberta = abrir_mensagem(self._canal, mensagem)
            except ValueError as erro:
                self._falhar(f"pacote lacrado recusado: {erro}")
                return
            self.recebidas_lacradas += 1
            self._entregar(_decodificar_valor(aberta))
            return
        # Modo claro (servidor sem chave configurada).
        self.recebidas_claro += 1
        self._entregar(mensagem)

    def _ao_parametros(self, mensagem: dict) -> None:
        if not self._espera_cifragem:
            # O servidor ofereceu cifragem e esta ligacao nao tem como
            # conferir a assinatura: rebaixar pro claro em silencio e
            # exatamente o que a especificacao nao deixa fazer.
            self._falhar("servidor ofereceu cifragem sem verificador local")
            return
        if self.estabelecido or self._canal is not None:
            self._falhar("parametros de canal repetidos na mesma conexao")
            return
        canal = (self._fabrica_canal() if self._fabrica_canal is not None
                 else CanalEncontroAparelho(verificar=self._verificar))
        try:
            troca = canal.receber_parametros(mensagem)
        except ValueError as erro:
            self.recusadas += 1
            self.estado = "falhou"
            self.motivo_falha = str(erro)
            canal.encerrar()
            return
        self._canal = canal
        self.estado = "estabelecido"
        # A kx_troca e a primeira (e unica) mensagem em claro da
        # conexao, como o servidor espera.
        self._transporte.enviar(troca)
        self._liberar_fila()

    def _entregar(self, mensagem: dict) -> None:
        if self.destino is None:
            raise ErroEncontro("ligacao do encontro sem destino ligado")
        self.destino.receber(mensagem)

    # -- queda, reconexao e encerramento ------------------------------

    def sinalizacao_caiu(self) -> None:
        """A conexao caiu: apaga o canal e espera oferta nova.

        A fila pendente e descartada de proposito: quem chama o
        `sinalizacao_caiu()` do cliente faz ele registrar de novo, e
        essas mensagens novas entram na fila da troca nova.
        """
        if self._canal is not None:
            self._canal.encerrar()
            self._canal = None
        self._fila = []
        if self.estado != "encerrado":
            self.motivo_falha = ""
            self.estado = ("aguardando_parametros" if self._espera_cifragem
                           else "claro")

    def encerrar(self) -> None:
        if self._canal is not None:
            self._canal.encerrar()
            self._canal = None
        self._fila = []
        self.estado = "encerrado"

    def visao(self) -> dict:
        """Retrato seguro da ligacao: so contadores e impressao curta."""
        return {
            "estado": self.estado,
            "motivo_falha": self.motivo_falha,
            "espera_cifragem": self._espera_cifragem,
            "impressao_digital": (self._canal.impressao_digital()
                                  if self._canal is not None else ""),
            "na_fila": len(self._fila),
            "enviadas_lacradas": self.enviadas_lacradas,
            "recebidas_lacradas": self.recebidas_lacradas,
            "enviadas_claro": self.enviadas_claro,
            "recebidas_claro": self.recebidas_claro,
            "recusadas": self.recusadas,
        }

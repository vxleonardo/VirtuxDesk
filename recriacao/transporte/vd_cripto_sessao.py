"""Cripto de sessao do transporte recriado do Virtux Desk.

Codigo novo e original (metodo REA), implementando o desenho da
ESPEC-RECRIACAO-02 secao 6.2 (a frente de cripto de 20/12/2026 trocou
o desenho proprio anterior — X25519+HKDF+HMAC caseiro — pelas
primitivas da especificacao, que vivem em vd_nacl):

1. Apresentacao: o CONTROLADO fala primeiro. Ele manda `SignedId`
   com o vinculo IdPk assinado DUAS vezes em camadas (prefixo cru de
   64 bytes por camada): a interna e a assinatura do servidor de
   encontro (secao 6.1); a externa e a assinatura do proprio
   controlado, com a chave de identidade dele, sobre o blob ja
   assinado pelo servidor. Junto vai a efemera Curve25519 dele.
2. Verificacao em duas camadas (controlador): abrir a interna com a
   chave publica do servidor prova o vinculo ID<->chave; abrir a
   externa com a chave que consta do IdPk prova que quem esta do
   outro lado detem a privada daquele ID. Falha em qualquer camada =
   abortar (falha fechada).
3. Chave de sessao: o controlador gera uma chave simetrica aleatoria
   de 32 bytes e um par efemero proprio, e manda `PublicKey` com a
   efemera dele e a simetrica SELADA em NaCl box pra efemera do
   controlado (nonce de 24 bytes todo zero). O controlado abre a
   caixa com a efemera privada dele. Caixa que nao abre = abortar.
4. Fluxo: NaCl secretbox com a chave simetrica, nonce = contador
   u64 little-endian pre-incrementado + 16 bytes zero, contadores
   independentes por direcao (o FluxoSecretbox de vd_nacl). Quadro
   recebido com 1 byte ou menos e ignorado sem avancar o contador.
5. Troca v1 (kx_versao=1 nos DOIS lados): a chave unica e dividida
   em uma por direcao com BLAKE2b chaveado (construcao fixada no
   registro da frente de cripto da ESPEC-02; definicao propria, sem
   intercambio confirmado com a referencia). Padrao e 0 = legado,
   uma chave so, byte a byte como a spec descreve.

Contratos de injecao (quem monta e o integrador):
- assinador_vinculo: callable() -> bytes com o blob IdPk da secao
  6.1 DESTE aparelho (assinatura do servidor || protobuf IdPk).
- assinador_identidade: callable(bytes) -> bytes com a assinatura
  Ed25519 de 64 bytes DESTE aparelho sobre o blob recebido.
- verificador: callable(bytes do SignedId) -> {"id", "chave_publica"}
  quando as duas camadas conferem, ou None. A fabrica
  verificador_spec() monta o verificador padrao da especificacao a
  partir da chave publica do servidor.

Sem SignedId nao ha sessao segura NESTE modulo: ele falha fechado.
O caminho legado sem cifragem da secao 6.2 item 6 e decisao do
integrador (a sessao roda sem aperto de mao), nunca padrao daqui.

A chave de sessao nunca aparece em visao(), repr ou log: so a
impressao digital curta (8 hex) pra conferencia verbal.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import pathlib
import time
from dataclasses import dataclass, field
from enum import Enum


def _carregar(nome, *caminhos):
    try:
        return __import__(nome)
    except ImportError:
        pass
    for caminho in caminhos:
        if caminho.is_file():
            spec = importlib.util.spec_from_file_location(nome, caminho)
            modulo = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(modulo)
            return modulo
    raise ImportError(nome)


_AQUI = pathlib.Path(__file__).resolve().parent
_nacl = _carregar("vd_nacl", _AQUI / "vd_nacl.py")
_cod = _carregar("vd_codificacao", _AQUI / "vd_codificacao.py")
_ident = _carregar("vd_identidade",
                   _AQUI.parent / "fundacao" / "vd_identidade.py")

ErroNacl = _nacl.ErroNacl
FluxoSecretbox = _nacl.FluxoSecretbox
NONCE_ZERO_24 = _nacl.NONCE_ZERO_24
Identidade = _ident.Identidade


# ------------------------------------------------- helpers herdados
# Mantidos porque o restante da recriacao os conhecia; o aperto de
# mao novo NAO os usa (a chave nao sai mais de HKDF).

def gerar_par_efemero(aleatorio=os.urandom):
    """Devolve (privada, publica) efemeras X25519 de 32 bytes cada."""
    return _nacl.gerar_par_x25519(aleatorio)


def segredo_compartilhado(privada: bytes, publica_remota: bytes) -> bytes:
    segredo = _nacl.x25519(privada, publica_remota)
    if segredo == b"\x00" * 32:
        raise ValueError("chave publica remota invalida")
    return segredo


def hkdf_sha256(segredo: bytes, sal: bytes, info: bytes,
                tamanho: int = 32) -> bytes:
    """HKDF-SHA256 do RFC 5869 (extrair e expandir)."""
    import hmac as _hmac
    if not sal:
        sal = b"\x00" * 32
    prk = _hmac.new(sal, segredo, hashlib.sha256).digest()
    saida, bloco, contador = b"", b"", 1
    while len(saida) < tamanho:
        bloco = _hmac.new(prk, bloco + info + bytes([contador]),
                          hashlib.sha256).digest()
        saida += bloco
        contador += 1
    return saida[:tamanho]


# ------------------------------------------------- verificador padrao

def verificador_spec(chave_publica_servidor: bytes):
    """Monta o verificador da especificacao (secao 6.2 item 2).

    Devolve callable(bytes do SignedId) -> {"id", "chave_publica"}
    ou None: abre a camada interna com a chave do servidor, le o
    IdPk, e abre a camada externa com a chave do IdPk.
    """
    servidor = bytes(chave_publica_servidor)

    def verificar(signed_id):
        try:
            bruto = bytes(signed_id)
            if len(bruto) <= 128:
                return None
            assinatura_externa, blob = bruto[:64], bruto[64:]
            assinatura_servidor, proto = blob[:64], blob[64:]
            if not Identidade.verificar(servidor, proto,
                                        assinatura_servidor):
                return None
            valores = _cod.decodificar("IdPk", proto)
            id_ = valores.get("id") or ""
            pk = valores.get("pk") or b""
            if not id_ or len(pk) != 32:
                return None
            if not Identidade.verificar(bytes(pk), blob,
                                        assinatura_externa):
                return None
            return {"id": id_, "chave_publica": bytes(pk)}
        except Exception:
            return None

    return verificar


# ------------------------------------------------------------- aperto de mao

class Estado(Enum):
    INICIAL = "inicial"
    AGUARDANDO_REMOTO = "aguardando_remoto"
    ESTABELECIDA = "estabelecida"
    FALHOU = "falhou"
    ENCERRADA = "encerrada"


@dataclass
class ApertoDeMao:
    """Um lado do aperto de mao da secao 6.2.

    Quem atende (controlado) usa apresentar() e
    receber_chave_publica(); quem conecta (controlador) usa iniciar()
    pra armar o estado e receber_apresentacao() quando o SignedId
    chega. verificador/assinador_vinculo/assinador_identidade sao os
    callable descritos no cabecalho do modulo.
    """

    meu_id: str
    verificador: object = None
    assinador_vinculo: object = None
    assinador_identidade: object = None
    kx_versao: int = 0
    prazo_s: float = 30.0
    _relogio: object = field(default=time.monotonic, repr=False)
    _aleatorio: object = field(default=os.urandom, repr=False)
    estado: Estado = field(default=Estado.INICIAL, init=False)
    motivo_falha: str = field(default="", init=False)
    _privada: bytes = field(default=b"", repr=False)
    _publica: bytes = field(default=b"", repr=False)
    _id_remoto: str = field(default="", repr=False)
    _chave_base: bytes = field(default=b"", repr=False)
    _fluxo: object = field(default=None, repr=False)
    _inicio: float = field(default=0.0, repr=False)

    # -- lado do controlado ----------------------------------------
    def apresentar(self) -> dict:
        """Constroi o SignedId (duas camadas) + a efemera deste lado."""
        if self.estado is not Estado.INICIAL:
            self._falhar("apresentacao fora de ordem")
            raise ValueError(self.motivo_falha)
        if self.assinador_vinculo is None \
                or self.assinador_identidade is None:
            self._falhar("este lado nao tem vinculo nem identidade "
                         "pra apresentar")
            raise ValueError(self.motivo_falha)
        self._privada, self._publica = _nacl.gerar_par_x25519(
            self._aleatorio)
        self._inicio = self._relogio()
        try:
            blob = bytes(self.assinador_vinculo())
            externa = bytes(self.assinador_identidade(blob))
        except Exception:
            self._falhar("assinador do vinculo/identidade falhou")
            raise ValueError(self.motivo_falha)
        if len(blob) <= 64 or len(externa) != 64:
            self._falhar("vinculo ou assinatura fora do formato da "
                         "secao 6.1/6.2")
            raise ValueError(self.motivo_falha)
        signed_id = externa + blob
        self.estado = Estado.AGUARDANDO_REMOTO
        return {"tipo": "SignedId", "signed_id": signed_id.hex(),
                "efemera": self._publica.hex(),
                "kx_version": int(self.kx_versao)}

    def receber_chave_publica(self, mensagem: dict) -> None:
        """Abre a caixa do PublicKey e instala a chave da sessao."""
        self._conferir_prazo()
        self._conferir_tipo(mensagem, "PublicKey")
        if self.estado is not Estado.AGUARDANDO_REMOTO:
            self._falhar("PublicKey fora de ordem")
            raise ValueError(self.motivo_falha)
        try:
            publica_remota = bytes.fromhex(
                str(mensagem.get("asymmetric_value", "")))
            selada = bytes.fromhex(str(mensagem.get("symmetric_value", "")))
        except ValueError:
            self._falhar("PublicKey malformado")
            raise ValueError(self.motivo_falha)
        negociada = int(mensagem.get("kx_version", 0) or 0)
        if negociada > int(self.kx_versao):
            self._falhar("controlador aplicou troca v1 sem este lado "
                         "ter anunciado suporte")
            raise ValueError(self.motivo_falha)
        try:
            chave = _nacl.box_abrir(self._privada, publica_remota,
                                    NONCE_ZERO_24, selada)
        except ErroNacl:
            self._falhar("a caixa da chave simetrica nao abriu")
            raise ValueError(self.motivo_falha)
        if len(chave) != 32:
            self._falhar("chave simetrica fora do tamanho (32 bytes)")
            raise ValueError(self.motivo_falha)
        # Quem atende ENVIA pela volta e RECEBE pela ida.
        self._instalar(chave, publica_remota, negociada, sou_controlador=False)
        self._privada = b""
        self.estado = Estado.ESTABELECIDA

    # -- lado do controlador ---------------------------------------
    def iniciar(self, id_remoto_esperado: str = "") -> None:
        """Arma o lado de quem conecta: quem fala primeiro e o outro."""
        if self.estado is not Estado.INICIAL:
            self._falhar("inicio fora de ordem")
            raise ValueError(self.motivo_falha)
        self._id_remoto = id_remoto_esperado
        self._inicio = self._relogio()
        self.estado = Estado.AGUARDANDO_REMOTO
        return None

    def receber_apresentacao(self, mensagem: dict,
                             id_esperado: str) -> dict:
        """Confere o SignedId em duas camadas e responde o PublicKey."""
        self._conferir_prazo()
        self._conferir_tipo(mensagem, "SignedId")
        if self.estado is not Estado.AGUARDANDO_REMOTO:
            self._falhar("apresentacao fora de ordem")
            raise ValueError(self.motivo_falha)
        if self.verificador is None:
            self._falhar("sem verificador de vinculo configurado")
            raise ValueError(self.motivo_falha)
        try:
            signed_id = bytes.fromhex(str(mensagem.get("signed_id", "")))
            efemera_remota = bytes.fromhex(str(mensagem.get("efemera", "")))
        except ValueError:
            signed_id, efemera_remota = b"", b""
        dados = self.verificador(signed_id) if signed_id else None
        if not dados or dados.get("id") != id_esperado \
                or len(efemera_remota) != 32:
            self._falhar("SignedId nao confere com o aparelho pedido")
            raise ValueError(self.motivo_falha)
        self._id_remoto = id_esperado
        self._privada, self._publica = _nacl.gerar_par_x25519(
            self._aleatorio)
        chave = self._aleatorio(32)
        try:
            selada = _nacl.box_lacrar(self._privada, efemera_remota,
                                      NONCE_ZERO_24, chave)
        except ErroNacl:
            self._falhar("nao deu pra selar a chave pra efemera remota")
            raise ValueError(self.motivo_falha)
        anunciada = int(mensagem.get("kx_version", 0) or 0)
        negociada = 1 if (int(self.kx_versao) >= 1 and anunciada >= 1) else 0
        # Quem conecta ENVIA pela ida e RECEBE pela volta.
        self._instalar(chave, efemera_remota, negociada, sou_controlador=True)
        self._privada = b""
        self.estado = Estado.ESTABELECIDA
        return {"tipo": "PublicKey",
                "asymmetric_value": self._publica.hex(),
                "symmetric_value": selada.hex(),
                "kx_version": negociada}

    # -- sessao estabelecida ---------------------------------------
    def lacrar(self, dados: bytes) -> bytes:
        """Lacra um quadro com secretbox (contador de envio proprio)."""
        self._exigir_estabelecida()
        return self._fluxo.lacrar(bytes(dados))

    def abrir(self, pacote: bytes):
        """Abre um quadro; None = quadro ignoravel (<= 1 byte, spec 6.2).

        Etiqueta que nao confere derruba o aperto (falha fechada).
        """
        self._exigir_estabelecida()
        try:
            return self._fluxo.abrir(bytes(pacote))
        except ErroNacl as exc:
            self._falhar("quadro cifrado nao abriu: %s" % exc)
            raise ValueError(self.motivo_falha) from exc

    def encerrar(self) -> None:
        if self._fluxo is not None:
            self._fluxo.encerrar()
            self._fluxo = None
        self._chave_base = b""
        self._privada = b""
        self.estado = Estado.ENCERRADA

    def visao(self) -> dict:
        """Retrato seguro: nunca traz chave de sessao nem privada."""
        return {"estado": self.estado.value, "meu_id": self.meu_id,
                "id_remoto": self._id_remoto,
                "motivo_falha": self.motivo_falha,
                "impressao_digital": self.impressao_digital()}

    def impressao_digital(self) -> str:
        if not self._chave_base:
            return ""
        return hashlib.sha256(self._chave_base).hexdigest()[:8]

    # -- internos ----------------------------------------------------
    def _instalar(self, chave_base, efemera_remota, negociada,
                  sou_controlador):
        self._chave_base = bytes(chave_base)
        if negociada >= 1:
            # A divisao pede as efemeras sempre na ordem (controlador,
            # controlado); cada lado monta o fluxo com a sua mao.
            if sou_controlador:
                ida, volta = _nacl.dividir_chaves_kx1(
                    self._chave_base, self._publica, efemera_remota)
                self._fluxo = FluxoSecretbox(ida, volta)
            else:
                ida, volta = _nacl.dividir_chaves_kx1(
                    self._chave_base, efemera_remota, self._publica)
                self._fluxo = FluxoSecretbox(volta, ida)
        else:
            self._fluxo = FluxoSecretbox(self._chave_base,
                                         self._chave_base)

    def _conferir_tipo(self, mensagem, tipo):
        if not isinstance(mensagem, dict) or mensagem.get("tipo") != tipo:
            self._falhar("mensagem inesperada no aperto de mao")
            raise ValueError(self.motivo_falha)

    def _conferir_prazo(self):
        if self._inicio and self._relogio() - self._inicio > self.prazo_s:
            self._falhar("aperto de mao passou do prazo")
            raise ValueError(self.motivo_falha)

    def _exigir_estabelecida(self):
        if self.estado is not Estado.ESTABELECIDA or self._fluxo is None:
            raise ValueError("sessao ainda nao estabelecida")

    def _falhar(self, motivo):
        self.motivo_falha = motivo
        self.estado = Estado.FALHOU
        self._chave_base = b""
        self._privada = b""
        if self._fluxo is not None:
            self._fluxo.encerrar()
            self._fluxo = None

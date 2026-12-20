#!/usr/bin/env python3
"""Virtux Desk — chave raiz do servidor de encontro (recriação).

Código novo, escrito a partir da ESPEC-RECRIACAO-02 §6.1: o servidor
(hbbs) tem um par Ed25519 de longo prazo, gerado na primeira subida.
É com a privada dele que o servidor assina o vínculo IdPk de cada
aparelho; a pública é a chave que os clientes conhecem/embutem.

Guarda no diretório de dados:
- ``id_ed25519``: a semente de 32 bytes da raiz, crua, permissão 0600.
  Nunca sai daqui, nunca entra em log nem em resposta.
- ``id_ed25519.pub``: os 32 bytes da chave pública, crus.

Nas subidas seguintes a mesma chave é carregada: trocar a raiz
invalidaria todos os vínculos já emitidos, então arquivo corrompido
ou pública divergente da semente é erro fatal (falha fechada), nunca
regeneração silenciosa.

A matemática Ed25519 vem de ``fundacao/vd_identidade`` (Identidade).
"""
import os
import sys
from pathlib import Path

_PASTA = Path(__file__).resolve().parent
_FUNDACAO = _PASTA.parent / "fundacao"
if str(_FUNDACAO) not in sys.path:
    sys.path.insert(0, str(_FUNDACAO))

try:
    from vd_identidade import Identidade
except ImportError:  # pragma: no cover
    Identidade = None

ARQUIVO_PRIVADO = "id_ed25519"
ARQUIVO_PUBLICO = "id_ed25519.pub"


class ErroChaveRaiz(RuntimeError):
    """Chave raiz ausente de forma irrecuperável ou corrompida."""


class ChaveRaiz:
    """Par Ed25519 raiz do servidor: carrega ou gera, assina e verifica."""

    def __init__(self, diretorio):
        if Identidade is None:
            raise ErroChaveRaiz("fundacao vd_identidade indisponivel")
        self.diretorio = Path(diretorio)
        self.caminho_privado = self.diretorio / ARQUIVO_PRIVADO
        self.caminho_publico = self.diretorio / ARQUIVO_PUBLICO
        self._identidade = None
        self.gerada_agora = False
        self._carregar_ou_gerar()

    # ---------- carga / geração ----------

    def _carregar_ou_gerar(self):
        self.diretorio.mkdir(parents=True, exist_ok=True)
        if self.caminho_privado.exists():
            bruto = self.caminho_privado.read_bytes()
            if len(bruto) == 64:  # semente + pública concatenadas
                semente = bruto[:32]
            elif len(bruto) == 32:
                semente = bruto
            else:
                raise ErroChaveRaiz(
                    "id_ed25519 com tamanho inesperado: %d" % len(bruto))
            identidade = Identidade(semente)
            if self.caminho_publico.exists():
                publica = self.caminho_publico.read_bytes()
                if publica != identidade.chave_publica:
                    raise ErroChaveRaiz(
                        "id_ed25519.pub nao confere com a chave privada")
            else:
                self._gravar_publica(identidade)
            self._identidade = identidade
            return
        identidade = Identidade.gerar()
        temporario = self.caminho_privado.with_suffix(".tmp")
        with open(temporario, "wb") as arq:
            arq.write(identidade._semente)
            arq.flush()
            os.fsync(arq.fileno())
        os.replace(temporario, self.caminho_privado)
        try:
            os.chmod(self.caminho_privado, 0o600)
        except OSError:
            pass
        self._gravar_publica(identidade)
        self._identidade = identidade
        self.gerada_agora = True

    def _gravar_publica(self, identidade):
        temporario = self.caminho_publico.with_suffix(".tmp")
        with open(temporario, "wb") as arq:
            arq.write(identidade.chave_publica)
            arq.flush()
            os.fsync(arq.fileno())
        os.replace(temporario, self.caminho_publico)
        try:
            os.chmod(self.caminho_publico, 0o644)
        except OSError:
            pass

    # ---------- uso ----------

    @property
    def chave_publica(self):
        return self._identidade.chave_publica

    def assinar(self, mensagem):
        """Assinatura Ed25519 crua (64 bytes) da raiz sobre a mensagem."""
        return self._identidade.assinar(bytes(mensagem))

    def verificar(self, mensagem, assinatura):
        """Verifica assinatura contra a pública DESTA raiz."""
        return Identidade.verificar(self.chave_publica, bytes(mensagem),
                                    bytes(assinatura))

    def verificar_com_publica(self, chave_publica, mensagem, assinatura):
        return Identidade.verificar(bytes(chave_publica), bytes(mensagem),
                                    bytes(assinatura))

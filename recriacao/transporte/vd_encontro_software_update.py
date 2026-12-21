"""Validação do SoftwareUpdate no cliente de encontro.

Recriação própria (método REA) a partir da ESPEC-RECRIACAO-02 §5.1:
o servidor de encontro pode anunciar uma nova versão (`SoftwareUpdate`,
com o endereço dela). Quem recebe não aceita qualquer anúncio:

- o tipo tem que ser exatamente `SoftwareUpdate` e os únicos campos
  são `tipo`, `versao` e `endereco` — campo desconhecido ou com cara
  de segredo recusa o anúncio inteiro;
- a versão anunciada tem que ser maior que a versão do programa em
  execução (comparação numérica por partes, com zeros à direita);
  igual ou menor é `versao_nao_nova` e não substitui nada;
- o endereço tem que ser https, sem credencial embutida e sem espaços;
- anúncio recusado nunca apaga um anúncio bom já aceito; o motivo da
  última recusa fica guardado pra diagnóstico;
- `resumo()` mostra só a versão aceita, sem o endereço completo.

Este módulo só valida e guarda. Baixar e instalar são passos
separados, fora daqui (ver o atualizador em extras).

Somente biblioteca padrão. Código novo, sem cópia de código anterior.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

__all__ = ["ValidadorSoftwareUpdate"]

_RE_VERSAO = re.compile(r"^\d+(\.\d+){0,3}$")
_CAMPOS = {"tipo", "versao", "endereco"}
_TRECHOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                    "secret", "api_key", "apikey", "credencial")
_TAMANHO_MAX_ENDERECO = 512


def _tupla_versao(versao):
    return tuple(int(p) for p in versao.split("."))


def _maior(a, b):
    ta, tb = _tupla_versao(a), _tupla_versao(b)
    n = max(len(ta), len(tb))
    ta += (0,) * (n - len(ta))
    tb += (0,) * (n - len(tb))
    return ta > tb


def _versao_valida(versao):
    return isinstance(versao, str) and not isinstance(versao, bool) \
        and bool(_RE_VERSAO.match(versao.strip()))


def _endereco_valido(endereco):
    if not isinstance(endereco, str) or isinstance(endereco, bool):
        return False
    endereco = endereco.strip()
    if not endereco or len(endereco) > _TAMANHO_MAX_ENDERECO:
        return False
    if any(c.isspace() for c in endereco):
        return False
    partes = urlparse(endereco)
    if partes.scheme != "https" or not partes.hostname:
        return False
    if partes.username or partes.password:
        return False
    return True


class ValidadorSoftwareUpdate:
    """Confere e guarda o anúncio de nova versão pro programa atual."""

    def __init__(self, versao_atual):
        if not _versao_valida(versao_atual):
            raise ValueError("versao_atual_invalida")
        self.versao_atual = versao_atual.strip()
        self._aceito = None
        self.recusas = 0
        self.ultimo_motivo_recusa = None

    def aplicar(self, mensagem):
        """Devolve (ok, motivo, anuncio). Sem ok, nada muda."""
        def recusar(motivo):
            self.recusas += 1
            self.ultimo_motivo_recusa = motivo
            return (False, motivo, None)

        if not isinstance(mensagem, dict):
            return recusar("anuncio_invalido")
        if mensagem.get("tipo") != "SoftwareUpdate":
            return recusar("tipo_invalido")
        for campo in mensagem:
            nome = str(campo).lower()
            if any(t in nome for t in _TRECHOS_SEGREDO):
                return recusar("campo_segredo")
            if campo not in _CAMPOS:
                return recusar("campo_desconhecido")
        versao = mensagem.get("versao")
        if not _versao_valida(versao):
            return recusar("versao_invalida")
        versao = versao.strip()
        if not _maior(versao, self.versao_atual):
            return recusar("versao_nao_nova")
        if self._aceito is not None and not _maior(
                versao, self._aceito["versao"]):
            return recusar("versao_nao_nova")
        endereco = mensagem.get("endereco")
        if not _endereco_valido(endereco):
            return recusar("endereco_invalido")
        self._aceito = {"versao": versao, "endereco": endereco.strip()}
        self.ultimo_motivo_recusa = None
        return (True, None, dict(self._aceito))

    def aceito(self):
        return dict(self._aceito) if self._aceito is not None else None

    def resumo(self):
        return {
            "versao_atual": self.versao_atual,
            "tem_atualizacao": self._aceito is not None,
            "versao": self._aceito["versao"] if self._aceito else None,
            "recusas": self.recusas,
            "ultimo_motivo_recusa": self.ultimo_motivo_recusa,
        }

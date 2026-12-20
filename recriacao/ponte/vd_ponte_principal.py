# -*- coding: utf-8 -*-
"""Backend real do grupo main da ponte FFI (original).

Liga o estado global do aparelho atras do inventario da ponte
(`vd_ponte_ffi.PonteFFI`), grupo por grupo como manda o README da
ponte: depois do `session_*`, este e o grupo `main_*` — janela
principal e estado global, na forma da ESPEC-RECRIACAO-01 §6.

Desenho:
- O backend guarda os dois nucleos reais ja recriados da fundacao:
  a configuracao do aparelho (`vd_config.ConfigAparelho`) e a
  identidade (`vd_identidade.Identidade`). Quem chama pode injetar
  os dois (testes usam pasta temporaria); sem injecao, carrega ou
  cria no diretorio de dados do usuario, fora do repo.
- Identidade exposta e so a parte publica: ID exibido, UUID, chave
  publica e impressao digital curta. A semente/chave privada nunca
  sai da Identidade e nunca passa pela ponte.
- Opcoes sao um conjunto fechado e nomeado (qualidade padrao,
  gravar sessao, servidor). Nome fora do conjunto, nome com cara
  de segredo e valor invalido sao recusados antes de tocar na
  configuracao; lote e atomico: valida tudo, so depois aplica e
  salva uma vez.
- Troca de ID passa pela mesma validacao da configuracao e salva;
  UUID nao troca por esta superficie (e o vinculo do aparelho).
- Toda leitura devolve dict novo, pra interface nao segurar nem
  mutar o objeto interno.
"""

from __future__ import annotations

import hashlib
import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fundacao"),
)

from vd_config import QUALIDADES, ConfigAparelho  # noqa: E402
from vd_identidade import Identidade  # noqa: E402

VERSAO = "1.0.0-recriacao"
NOME = "VirtuxDesk"

_OPCOES_TEXTO = ("servidor", "qualidade_padrao")
_OPCOES_BOOL = ("gravar_sessao",)
OPCOES = _OPCOES_TEXTO + _OPCOES_BOOL
_TRECHOS_SEGREDO = ("senha", "password", "token", "secret", "chave", "api_key", "apikey", "privad")


def _parece_segredo(nome: str) -> bool:
    n = (nome or "").lower()
    return any(t in n for t in _TRECHOS_SEGREDO)


def _impressao_curta(chave_publica: bytes) -> str:
    resumo = hashlib.sha256(chave_publica).hexdigest()[:16].upper()
    return " ".join(resumo[i : i + 4] for i in range(0, 16, 4))


class BackendPrincipal:
    """Metodos nomeados igual as funcoes main_* do inventario."""

    def __init__(self, config: ConfigAparelho | None = None,
                 identidade: Identidade | None = None, pasta=None):
        self._pasta = pasta
        self._config = config or ConfigAparelho.carregar_ou_criar(pasta)
        self._identidade = identidade or Identidade.carregar_ou_gerar(pasta)

    # ---------- visao ----------

    def _opcoes(self) -> dict:
        return {
            "servidor": self._config.servidor,
            "servidor_embutido": not bool(self._config.servidor.strip()),
            "qualidade_padrao": self._config.qualidade_padrao,
            "gravar_sessao": self._config.gravar_sessao,
        }

    def _estado(self) -> dict:
        return {
            "nome": NOME,
            "versao": VERSAO,
            "id_exibido": self._config.id_exibido,
            "uuid_aparelho": self._config.uuid_aparelho,
            "impressao_digital": _impressao_curta(self._identidade.chave_publica),
            "opcoes": self._opcoes(),
        }

    # ---------- leituras (sincronas) ----------

    def main_versao(self):
        return {"nome": NOME, "versao": VERSAO}

    def main_estado(self):
        return self._estado()

    def main_meu_id(self):
        return {"id_exibido": self._config.id_exibido}

    def main_uuid(self):
        return {"uuid_aparelho": self._config.uuid_aparelho}

    def main_identidade_publica(self):
        return {
            "chave_publica_base64": self._identidade.chave_publica_base64,
            "impressao_digital": _impressao_curta(self._identidade.chave_publica),
        }

    def main_opcoes(self):
        return self._opcoes()

    def main_opcao(self, nome=""):
        nome = (nome or "").strip()
        if _parece_segredo(nome):
            raise ValueError("opcao sensivel nao passa pela ponte")
        if nome not in OPCOES:
            raise ValueError(f"opcao desconhecida: {nome or '(vazia)'}")
        return {"nome": nome, "valor": getattr(self._config, nome)}

    # ---------- escritas (assincronas) ----------

    def _validar_opcao(self, nome, valor):
        if _parece_segredo(nome):
            raise ValueError("opcao sensivel nao passa pela ponte")
        if nome not in OPCOES:
            raise ValueError(f"opcao desconhecida: {nome or '(vazia)'}")
        if nome in _OPCOES_BOOL:
            if not isinstance(valor, bool):
                raise ValueError(f"{nome} precisa ser verdadeiro ou falso")
        elif nome == "qualidade_padrao":
            if valor not in QUALIDADES:
                raise ValueError(
                    f"qualidade_padrao precisa ser uma de: {', '.join(QUALIDADES)}")
        elif not isinstance(valor, str):
            raise ValueError(f"{nome} precisa ser texto")

    def _aplicar_e_salvar(self, pares: dict):
        anterior = {n: getattr(self._config, n) for n in pares}
        try:
            for nome, valor in pares.items():
                setattr(self._config, nome, valor)
            self._config.validar()
            self._config.salvar(self._pasta)
        except Exception:
            for nome, valor in anterior.items():
                setattr(self._config, nome, valor)
            raise
        return self._estado()

    def main_definir_opcao(self, nome="", valor=None):
        nome = (nome or "").strip()
        self._validar_opcao(nome, valor)
        return self._aplicar_e_salvar({nome: valor})

    def main_definir_opcoes(self, opcoes=None):
        if not isinstance(opcoes, dict) or not opcoes:
            raise ValueError("lote de opcoes precisa ser objeto nao vazio")
        pares = {}
        for nome, valor in opcoes.items():
            nome = (nome or "").strip()
            self._validar_opcao(nome, valor)
            pares[nome] = valor
        return self._aplicar_e_salvar(pares)

    def main_trocar_id(self, novo_id=None):
        if not isinstance(novo_id, int) or isinstance(novo_id, bool):
            raise ValueError("novo ID precisa ser numero inteiro")
        return self._aplicar_e_salvar_id(novo_id)

    def _aplicar_e_salvar_id(self, novo_id):
        anterior = self._config.id_exibido
        try:
            self._config.id_exibido = novo_id
            self._config.validar()
            self._config.salvar(self._pasta)
        except Exception:
            self._config.id_exibido = anterior
            raise
        return self._estado()


# Funcoes do grupo: nome -> (sincrona, de_sessao)
FUNCOES_PRINCIPAL = {
    "main_versao": (True, False),
    "main_estado": (True, False),
    "main_meu_id": (True, False),
    "main_uuid": (True, False),
    "main_identidade_publica": (True, False),
    "main_opcoes": (True, False),
    "main_opcao": (True, False),
    "main_definir_opcao": (False, False),
    "main_definir_opcoes": (False, False),
    "main_trocar_id": (False, False),
}


def registrar_grupo_principal(ponte) -> None:
    """Registra o grupo main no inventario da ponte."""
    for nome, (sincrona, de_sessao) in FUNCOES_PRINCIPAL.items():
        ponte.registrar(nome, sincrona=sincrona, de_sessao=de_sessao)

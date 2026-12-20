# -*- coding: utf-8 -*-
"""Catalogo local de pares recentes e favoritos (original).

Escrito do zero a partir da ESPEC-RECRIACAO-02 e da organizacao de
catalogo de enderecos dos programas de acesso remoto (AnyDesk
Address Book, TeamViewer Computers & Contacts): quem ja foi atendido
volta numa lista de recentes ordenada pelo ultimo uso, e o prestador
fixa favoritos com apelido e grupo pra achar sem digitar o ID.

Regras:
- Identificador e so digitos, 6 a 12. Apelido ate 60, grupo ate 40 e
  plataforma ate 30 caracteres; campo fora disso e recusado.
- Registrar uso sobe o par pro topo dos recentes, soma o uso e guarda
  apelido/plataforma quando vierem; recente sem uso novo nao duplica.
- Favorito nao sai na limpeza dos recentes. Esquecer apaga tudo do par.
- O arquivo fica no diretorio de dados do usuario, fora do repo, em
  JSON com versao, gravacao atomica e permissao 0600. Campo com cara
  de segredo recusa a gravacao e arquivo com segredo e ignorado.
- Nada de rede, nada de credencial: so dado publico do aparelho.
"""

from __future__ import annotations

import json
import os
import tempfile
import time

_SENSIVEIS = ("senha", "password", "token", "secret", "chave", "api_key", "apikey")
VERSAO = 1


class ErroPares(Exception):
    def __init__(self, codigo, mensagem=""):
        super().__init__(mensagem or codigo)
        self.codigo = codigo


def _tem_segredo(obj) -> bool:
    if isinstance(obj, dict):
        return any(any(s in str(k).lower() for s in _SENSIVEIS) or _tem_segredo(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return any(_tem_segredo(v) for v in obj)
    return False


def _id_valido(v) -> bool:
    return isinstance(v, str) and v.isdigit() and 6 <= len(v) <= 12


def _texto(v, teto, campo):
    if v is None:
        return ""
    if not isinstance(v, str) or len(v.strip()) > teto:
        raise ErroPares("campo_invalido", f"{campo} invalido")
    return v.strip()


class CatalogoPares:
    def __init__(self, caminho=None, relogio=time.time, teto_recentes=50):
        if not (1 <= int(teto_recentes) <= 500):
            raise ErroPares("teto_invalido", "teto de recentes fora da faixa")
        self._caminho = caminho
        self._relogio = relogio
        self._teto = int(teto_recentes)
        self._pares: dict[str, dict] = {}
        if caminho and os.path.exists(caminho):
            self.carregar()

    # ---------- persistencia ----------
    def _visao(self):
        return {"versao": VERSAO, "pares": [dict(p) for p in self._ordenados()]}

    def salvar(self):
        if not self._caminho:
            return False
        dados = self._visao()
        if _tem_segredo(dados):
            raise ErroPares("segredo_recusado", "catalogo com campo de segredo nao grava")
        pasta = os.path.dirname(os.path.abspath(self._caminho))
        os.makedirs(pasta, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=pasta, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(dados, f, ensure_ascii=False, sort_keys=True)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self._caminho)
        except BaseException:
            try: os.unlink(tmp)
            except OSError: pass
            raise
        return True

    def carregar(self):
        try:
            with open(self._caminho, encoding="utf-8") as f:
                dados = json.load(f)
        except Exception:
            self._pares = {}
            return False
        if not isinstance(dados, dict) or _tem_segredo(dados):
            self._pares = {}
            return False
        pares = {}
        for item in dados.get("pares", []):
            if isinstance(item, dict) and _id_valido(item.get("identificador")):
                pares[item["identificador"]] = self._normalizar(item)
        self._pares = pares
        return True

    def _normalizar(self, item):
        return {
            "identificador": item["identificador"],
            "apelido": _texto(item.get("apelido"), 60, "apelido"),
            "grupo": _texto(item.get("grupo"), 40, "grupo"),
            "plataforma": _texto(item.get("plataforma"), 30, "plataforma"),
            "favorito": bool(item.get("favorito", False)),
            "usos": max(0, int(item.get("usos", 0))),
            "ultimo_uso": float(item.get("ultimo_uso", 0) or 0),
            "criado_em": float(item.get("criado_em", 0) or 0),
        }

    def _ordenados(self):
        return sorted(self._pares.values(), key=lambda p: (-p["ultimo_uso"], p["identificador"]))

    # ---------- escrita ----------
    def registrar_uso(self, identificador, apelido=None, grupo=None, plataforma=None):
        if not _id_valido(identificador):
            raise ErroPares("id_invalido", "identificador precisa de 6 a 12 digitos")
        agora = float(self._relogio())
        atual = self._pares.get(identificador)
        novo = atual or {"identificador": identificador, "apelido": "", "grupo": "",
                          "plataforma": "", "favorito": False, "usos": 0,
                          "ultimo_uso": 0.0, "criado_em": agora}
        for campo, valor, teto in (("apelido", apelido, 60), ("grupo", grupo, 40), ("plataforma", plataforma, 30)):
            if valor is not None:
                novo[campo] = _texto(valor, teto, campo)
        novo["usos"] += 1
        novo["ultimo_uso"] = agora
        self._pares[identificador] = novo
        self._podar()
        self.salvar()
        return dict(novo)

    def _podar(self):
        recentes = [p for p in self._ordenados() if not p["favorito"]]
        for extra in recentes[self._teto:]:
            self._pares.pop(extra["identificador"], None)

    def definir_favorito(self, identificador, favorito):
        if not isinstance(favorito, bool):
            raise ErroPares("campo_invalido", "favorito precisa ser verdadeiro ou falso")
        par = self._pares.get(identificador)
        if par is None:
            raise ErroPares("par_desconhecido", "par fora do catalogo")
        par["favorito"] = favorito
        self.salvar()
        return dict(par)

    def esquecer(self, identificador) -> bool:
        ok = self._pares.pop(identificador, None) is not None
        if ok:
            self.salvar()
        return ok

    def limpar_recentes(self) -> int:
        antes = len(self._pares)
        self._pares = {k: v for k, v in self._pares.items() if v["favorito"]}
        removidos = antes - len(self._pares)
        if removidos:
            self.salvar()
        return removidos

    # ---------- leitura ----------
    def listar(self, modo="recentes", busca=""):
        termo = (busca or "").strip().lower()
        itens = self._ordenados()
        if modo == "favoritos":
            itens = [p for p in itens if p["favorito"]]
        elif modo != "recentes":
            raise ErroPares("modo_invalido", "modo precisa ser recentes ou favoritos")
        if termo:
            itens = [p for p in itens if termo in p["identificador"] or termo in p["apelido"].lower() or termo in p["grupo"].lower()]
        return [dict(p) for p in itens]

    def estado(self):
        itens = list(self._pares.values())
        return {"total": len(itens), "favoritos": sum(1 for p in itens if p["favorito"]),
                "recentes": sum(1 for p in itens if not p["favorito"])}

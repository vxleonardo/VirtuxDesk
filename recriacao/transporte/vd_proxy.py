# -*- coding: utf-8 -*-
"""Configuracao de proxy de saida do Virtux Desk (original).

Escrito do zero a partir da ESPEC-RECRIACAO-02 e da documentacao
publica de configuracoes de rede dos programas de acesso remoto
(Settings > Network > Proxy: SOCKS5 ou HTTP, com usuario e senha
opcionais): quando a rede do prestador so sai por um proxy, o
cliente usa esse caminho pras conexoes de encontro e rele.

Regras:
- Tipos fechados: "socks5" e "http". Porta padrao por tipo
  (socks5 1080, http 8080) quando nenhuma e informada; porta
  explicita precisa estar entre 1 e 65535.
- Endereco e so o hospedeiro (nome ou IP), sem esquema, sem
  caminho e sem espacos; porta embutida no fim ("host:porta")
  e separada e validada igual.
- A senha do proxy NUNCA e gravada: ela vive so na memoria
  deste processo, definida por definir_senha(), e a visao so
  diz se ela existe (tem_senha). O arquivo guarda so os campos
  publicos, em JSON com versao, gravacao atomica e permissao
  0600, no diretorio de dados do usuario, fora do repo.
- Campo com cara de segredo no arquivo faz o arquivo inteiro
  ser ignorado na carga, e segredo na visao recusa a gravacao.
- Testar a conexao e por sonda injetavel; sem sonda, o teste
  falha fechado dizendo que nao ha como testar. Nada aqui abre
  soquete por conta propria.
"""

from __future__ import annotations

import json
import os
import re
import tempfile

_SENSIVEIS = ("senha", "password", "token", "secret", "chave", "api_key", "apikey")
TIPOS = ("socks5", "http")
_PORTA_PADRAO = {"socks5": 1080, "http": 8080}
VERSAO = 1
_HOST_RE = re.compile(r"^[A-Za-z0-9._\-]+$")


class ErroProxy(Exception):
    def __init__(self, codigo, mensagem=""):
        super().__init__(mensagem or codigo)
        self.codigo = codigo


def _tem_segredo(obj) -> bool:
    if isinstance(obj, dict):
        return any(any(s in str(k).lower() for s in _SENSIVEIS) or _tem_segredo(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return any(_tem_segredo(v) for v in obj)
    return False


def _dividir_endereco(endereco):
    """Devolve (hospedeiro, porta_ou_None) ou levanta ErroProxy."""
    if not isinstance(endereco, str):
        raise ErroProxy("endereco_invalido", "endereco do proxy invalido")
    texto = endereco.strip()
    if not texto or "://" in texto or "/" in texto or any(c.isspace() for c in texto):
        raise ErroProxy("endereco_invalido", "endereco do proxy invalido")
    porta = None
    if texto.count(":") == 1:
        hospedeiro, _, trecho = texto.partition(":")
        if not trecho.isdigit():
            raise ErroProxy("porta_invalida", "porta do proxy invalida")
        porta = int(trecho)
        texto = hospedeiro
    elif ":" in texto:
        raise ErroProxy("endereco_invalido", "endereco do proxy invalido")
    if not _HOST_RE.match(texto) or len(texto) > 253:
        raise ErroProxy("endereco_invalido", "endereco do proxy invalido")
    return texto, porta


def _validar_porta(porta):
    if isinstance(porta, bool) or not isinstance(porta, int) or not (1 <= porta <= 65535):
        raise ErroProxy("porta_invalida", "porta do proxy fora da faixa")
    return porta


class ConfigProxy:
    def __init__(self, caminho=None, testar_conexao=None):
        self._caminho = caminho
        self._testar = testar_conexao
        self._ativo = False
        self._tipo = "socks5"
        self._endereco = ""
        self._porta = None
        self._usuario = ""
        self._senha = None  # so memoria, nunca vai pro arquivo
        if caminho and os.path.exists(caminho):
            self.carregar()

    # ---------- persistencia (so campos publicos) ----------
    def _publico(self):
        return {"versao": VERSAO, "ativo": self._ativo, "tipo": self._tipo,
                "endereco": self._endereco, "porta": self._porta,
                "usuario": self._usuario}

    def salvar(self):
        if not self._caminho:
            return False
        dados = self._publico()
        if _tem_segredo(dados):
            raise ErroProxy("segredo_recusado", "configuracao com segredo nao grava")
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
            return False
        if not isinstance(dados, dict) or _tem_segredo(dados):
            return False
        try:
            tipo = dados.get("tipo", "socks5")
            if tipo not in TIPOS:
                return False
            endereco = dados.get("endereco", "") or ""
            porta_emb = None
            if endereco:
                endereco, porta_emb = _dividir_endereco(endereco)
            porta = dados.get("porta", porta_emb)
            if porta is not None:
                porta = _validar_porta(porta)
            usuario = dados.get("usuario", "") or ""
            if not isinstance(usuario, str) or len(usuario.strip()) > 120:
                return False
        except ErroProxy:
            return False
        self._tipo = tipo
        self._endereco = endereco
        self._porta = porta
        self._usuario = usuario.strip()
        self._ativo = bool(dados.get("ativo", False)) and bool(endereco)
        return True

    # ---------- escrita ----------
    def definir(self, ativo=None, tipo=None, endereco=None, porta=None, usuario=None):
        novo_tipo = self._tipo if tipo is None else tipo
        if novo_tipo not in TIPOS:
            raise ErroProxy("tipo_invalido", "tipo precisa ser socks5 ou http")
        novo_end, novo_porta = self._endereco, self._porta
        if endereco is not None:
            novo_end, porta_emb = _dividir_endereco(endereco)
            if porta_emb is not None:
                novo_porta = porta_emb
        if porta is not None:
            novo_porta = _validar_porta(porta)
        novo_usuario = self._usuario
        if usuario is not None:
            if not isinstance(usuario, str) or len(usuario.strip()) > 120:
                raise ErroProxy("usuario_invalido", "usuario do proxy invalido")
            novo_usuario = usuario.strip()
        novo_ativo = self._ativo if ativo is None else bool(ativo)
        if novo_ativo and not novo_end:
            raise ErroProxy("endereco_invalido", "proxy ativo precisa de endereco")
        self._tipo, self._endereco, self._porta = novo_tipo, novo_end, novo_porta
        self._usuario, self._ativo = novo_usuario, novo_ativo
        self.salvar()
        return self.visao()

    def definir_senha(self, senha):
        if not isinstance(senha, str) or not senha or len(senha) > 512:
            raise ErroProxy("senha_invalida", "senha do proxy invalida")
        self._senha = senha
        return self.visao()

    def limpar_senha(self):
        tinha = self._senha is not None
        self._senha = None
        return {"tinha_senha": tinha, **self.estado()}

    def limpar(self):
        self._ativo, self._tipo, self._endereco = False, "socks5", ""
        self._porta, self._usuario, self._senha = None, "", None
        self.salvar()
        return self.visao()

    # ---------- leitura ----------
    def porta_efetiva(self):
        return self._porta if self._porta is not None else _PORTA_PADRAO[self._tipo]

    def visao(self):
        return {"ativo": self._ativo, "tipo": self._tipo, "endereco": self._endereco,
                "porta": self.porta_efetiva() if self._endereco else None,
                "porta_explicita": self._porta, "usuario": self._usuario,
                "tem_senha": self._senha is not None,
                "configurado": bool(self._endereco)}

    def estado(self):
        v = self.visao()
        return {"ativo": v["ativo"], "configurado": v["configurado"],
                "tipo": v["tipo"], "tem_senha": v["tem_senha"]}

    def destino(self):
        """(tipo, endereco, porta) pro transporte, ou None se desligado."""
        if not self._ativo or not self._endereco:
            return None
        return (self._tipo, self._endereco, self.porta_efetiva())

    def url_mascarada(self):
        if not self._endereco:
            return ""
        auth = ""
        if self._usuario:
            auth = self._usuario + (":****" if self._senha is not None else "") + "@"
        return f"{self._tipo}://{auth}{self._endereco}:{self.porta_efetiva()}"

    def testar(self):
        if not self._endereco:
            return {"ok": False, "motivo": "sem_endereco"}
        if self._testar is None:
            return {"ok": False, "motivo": "sem_sonda"}
        try:
            resultado = self._testar(self._tipo, self._endereco, self.porta_efetiva(),
                                     self._usuario, self._senha is not None)
        except Exception:
            return {"ok": False, "motivo": "sonda_falhou"}
        if isinstance(resultado, dict):
            return {"ok": bool(resultado.get("ok")), "motivo": str(resultado.get("motivo", ""))[:120]}
        return {"ok": bool(resultado), "motivo": ""}

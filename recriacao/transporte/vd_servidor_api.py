# -*- coding: utf-8 -*-
"""Servidor de API local recriado do Virtux Desk (original).

Nucleo de politica do servidor de API HTTP local (ESPEC-01 §6 +
ESPEC-02): e por ele que ferramentas da propria maquina consultam o
estado do aparelho. Desenho:
- Desligado por padrao. Ligacao padrao so na propria maquina
  (127.0.0.1); endereco fora dela so com token definido.
- Porta padrao 21114 (a porta de API do ecossistema), faixa 1-65535.
- Token so na memoria do processo: nunca vai pro arquivo (JSON 0600
  fora do repo, so campos publicos), nunca volta nas respostas
  (so tem_token) e arquivo com campo de segredo e ignorado.
- Quem serve HTTP de verdade e um executor injetavel; sem executor,
  iniciar falha fechado (sem_executor), nunca um rodando inventado.
- autorizar() compara o token em tempo constante; sem token e com
  ligacao local, autoriza; ligacao externa sem token nunca autoriza.
"""
from __future__ import annotations
import hmac, json, os, tempfile

_SENSIVEIS = ("senha", "password", "token", "secret", "chave", "api_key", "apikey")
LOCAIS = ("127.0.0.1", "::1", "localhost")

def _tem_segredo(obj):
    if isinstance(obj, dict):
        return any(any(s in str(k).lower() for s in _SENSIVEIS) or _tem_segredo(v) for k, v in obj.items())
    if isinstance(obj, list):
        return any(_tem_segredo(v) for v in obj)
    return False

class ErroServidorApi(ValueError):
    pass

class ServidorApi:
    def __init__(self, diretorio=None, executor=None):
        self._dir = diretorio
        self._executor = executor
        self._ativo = False
        self._endereco = "127.0.0.1"
        self._porta = 21114
        self._token = None
        self._rodando = False
        self._ultimo_erro = ""
        self._carregar()

    def _caminho(self):
        return os.path.join(self._dir, "servidor-api.json") if self._dir else None

    def _carregar(self):
        c = self._caminho()
        if not c or not os.path.exists(c):
            return
        try:
            dados = json.load(open(c, encoding="utf-8"))
        except Exception:
            return
        if not isinstance(dados, dict) or _tem_segredo(dados):
            return
        try:
            self.definir(ativo=dados.get("ativo"), endereco=dados.get("endereco"),
                         porta=dados.get("porta"), _salvar=False)
        except ErroServidorApi:
            pass

    def _salvar(self):
        c = self._caminho()
        if not c:
            return
        os.makedirs(self._dir, exist_ok=True)
        publico = {"versao": 1, "ativo": self._ativo, "endereco": self._endereco, "porta": self._porta}
        fd, tmp = tempfile.mkstemp(dir=self._dir, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(publico, f, ensure_ascii=False)
            os.chmod(tmp, 0o600)
            os.replace(tmp, c)
        except Exception:
            try: os.unlink(tmp)
            except OSError: pass
            raise

    def definir(self, ativo=None, endereco=None, porta=None, _salvar=True):
        if self._rodando:
            raise ErroServidorApi("pare o servidor antes de mudar endereco ou porta")
        if endereco is not None:
            e = str(endereco).strip()
            if not e or any(ch.isspace() for ch in e) or "/" in e or ":" in e.rstrip("::1"):
                if e != "::1":
                    raise ErroServidorApi("endereco de ligacao invalido")
            endereco = e
        if porta is not None:
            if isinstance(porta, bool) or not isinstance(porta, int) or not 1 <= porta <= 65535:
                raise ErroServidorApi("porta fora da faixa 1 a 65535")
        novo_end = self._endereco if endereco is None else endereco
        if novo_end not in LOCAIS and self._token is None and (ativo is True or self._ativo):
            raise ErroServidorApi("endereco fora da maquina exige token definido")
        if ativo is not None:
            self._ativo = bool(ativo)
        if endereco is not None:
            self._endereco = endereco
        if porta is not None:
            self._porta = porta
        if _salvar:
            self._salvar()
        return self.estado()

    def definir_token(self, token=""):
        t = (token or "").strip()
        if t and len(t) < 8:
            raise ErroServidorApi("token muito curto (minimo 8)")
        self._token = t or None
        return self.estado()

    def limpar_token(self):
        if self._endereco not in LOCAIS and self._rodando:
            raise ErroServidorApi("ligacao externa nao pode ficar sem token com o servidor rodando")
        self._token = None
        return self.estado()

    def autorizar(self, token_apresentado=None):
        if not self._rodando:
            return False
        if self._token is None:
            return self._endereco in LOCAIS
        return bool(token_apresentado) and hmac.compare_digest(str(token_apresentado), self._token)

    def iniciar(self):
        if not self._ativo:
            raise ErroServidorApi("servidor de API desligado nas definicoes")
        if self._rodando:
            return self.estado()
        if self._endereco not in LOCAIS and self._token is None:
            raise ErroServidorApi("endereco fora da maquina exige token definido")
        if self._executor is None:
            self._ultimo_erro = "sem_executor"
            raise ErroServidorApi("sem executor HTTP ligado (sem_executor)")
        try:
            self._executor.iniciar(self._endereco, self._porta)
        except Exception as erro:
            self._ultimo_erro = type(erro).__name__
            raise ErroServidorApi(f"executor falhou ao iniciar: {type(erro).__name__}") from None
        self._rodando = True
        self._ultimo_erro = ""
        return self.estado()

    def parar(self):
        if self._rodando and self._executor is not None:
            try: self._executor.parar()
            except Exception: pass
        self._rodando = False
        return self.estado()

    def testar(self):
        if self._executor is None:
            return {"ok": False, "motivo": "sem_executor"}
        sonda = getattr(self._executor, "testar", None)
        if sonda is None:
            return {"ok": False, "motivo": "sem_sonda"}
        try:
            return {"ok": bool(sonda(self._endereco, self._porta)), "motivo": ""}
        except Exception as erro:
            return {"ok": False, "motivo": type(erro).__name__}

    def estado(self):
        return {"ativo": self._ativo, "rodando": self._rodando, "endereco": self._endereco,
                "porta": self._porta, "tem_token": self._token is not None,
                "ligacao_local": self._endereco in LOCAIS, "ultimo_erro": self._ultimo_erro}

    def visao(self):
        e = self.estado()
        e["url"] = f"http://{self._endereco}:{self._porta}" if self._ativo else ""
        return e

    def limpar(self):
        self.parar()
        self._token = None
        self._ativo = False
        self._endereco = "127.0.0.1"
        self._porta = 21114
        self._salvar()
        return self.estado()

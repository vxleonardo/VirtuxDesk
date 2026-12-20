# -*- coding: utf-8 -*-
"""Executor HTTP real do servidor de API local do Virtux Desk (original).

Fecha a injecao deixada pelo nucleo `vd_servidor_api`: quem servia
HTTP era um executor injetavel e, sem ele, iniciar falhava fechado
(sem_executor). Este modulo e esse executor, escrito do zero a
partir da ESPEC-01 §6 e da ESPEC-02:

- Serve HTTP de verdade com a biblioteca padrao (http.server em
  fio separada), atras do contrato do nucleo: iniciar(endereco,
  porta), parar() e testar(endereco, porta).
- Rotas de leitura apenas: GET /saude (publica, so diz que esta
  vivo), GET /estado e GET /visao (o que o fornecedor devolver).
- Autorizacao delegada: o token chega no cabecalho X-API-Key ou
  em Authorization: Bearer e e conferido pelo chamador injetado
  (normalmente o autorizar() do nucleo, em tempo constante).
  O executor nunca guarda, registra ou devolve o token.
- Falha fechada: sem fornecedor de estado, /estado e /visao
  respondem 503; estado com campo com cara de segredo nao e
  servido (500 estado_com_segredo); metodo fora de GET e 405;
  caminho desconhecido e 404; nao autorizado e 401.
- A fabrica do servidor HTTP e injetavel; a padrao monta o
  ThreadingHTTPServer da biblioteca padrao. iniciar repetido com
  o servidor no ar e parar repetido sao seguros.
- testar() faz uma chamada HTTP de verdade em /saude; o cliente
  HTTP e injetavel e, sem rede, devolve False sem inventar ok.
"""
from __future__ import annotations

import json
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_SENSIVEIS = ("senha", "password", "token", "secret", "chave", "api_key", "apikey")
ROTAS_PUBLICAS = ("/saude",)
ROTAS_ESTADO = ("/estado", "/visao")


class ErroExecutorHttpApi(ValueError):
    pass


_PUBLICOS = ("tem_token", "tem_senha", "tem_chave")


def _tem_segredo(obj):
    if isinstance(obj, dict):
        return any(
            (
                str(k).lower() not in _PUBLICOS
                and any(s in str(k).lower() for s in _SENSIVEIS)
            )
            or _tem_segredo(v)
            for k, v in obj.items()
        )
    if isinstance(obj, (list, tuple)):
        return any(_tem_segredo(v) for v in obj)
    return False


def _token_do_cabecalho(cabecalhos):
    """Extrai o token apresentado sem guardar nem registrar."""
    if cabecalhos is None:
        return None
    chave = cabecalhos.get("X-API-Key")
    if chave:
        return str(chave).strip() or None
    auth = cabecalhos.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    return None


class ExecutorHttpApi:
    def __init__(self, fornecedor=None, autorizar=None, fabrica_servidor=None,
                 cliente_http=None):
        # fornecedor: callable() -> dict, ou objeto com estado()/visao()
        self._fornecedor = fornecedor
        # autorizar: callable(token|None) -> bool; sem ele, so local decide fora
        self._autorizar = autorizar
        self._fabrica = fabrica_servidor or self._fabrica_padrao
        self._cliente = cliente_http
        self._servidor = None
        self._fio = None
        self._endereco = None
        self._porta = None
        self._trava = threading.Lock()

    # -- fabrica padrao -------------------------------------------------
    @staticmethod
    def _fabrica_padrao(endereco, porta, manipulador):
        return ThreadingHTTPServer((endereco, porta), manipulador)

    # -- contrato do nucleo ---------------------------------------------
    @property
    def rodando(self):
        return self._servidor is not None

    def iniciar(self, endereco, porta):
        with self._trava:
            if self._servidor is not None:
                return {"endereco": self._endereco, "porta": self._porta,
                        "rodando": True}
            manipulador = self._montar_manipulador()
            servidor = self._fabrica(endereco, porta, manipulador)
            fio = threading.Thread(target=servidor.serve_forever, daemon=True)
            fio.start()
            self._servidor = servidor
            self._fio = fio
            # porta 0 (efemera) resolve pra porta real escolhida pelo SO
            real = getattr(servidor, "server_address", None)
            self._endereco = endereco
            self._porta = int(real[1]) if real and len(real) > 1 else int(porta)
            return {"endereco": self._endereco, "porta": self._porta,
                    "rodando": True}

    def parar(self):
        with self._trava:
            servidor, self._servidor = self._servidor, None
            self._fio = None
        if servidor is not None:
            try:
                servidor.shutdown()
            except Exception:
                pass
            try:
                servidor.server_close()
            except Exception:
                pass
        return {"rodando": False}

    def testar(self, endereco, porta):
        alvo = f"http://{endereco}:{porta}/saude"
        try:
            if self._cliente is not None:
                return bool(self._cliente(alvo))
            pedido = urllib.request.Request(alvo, method="GET")
            with urllib.request.urlopen(pedido, timeout=2) as resp:
                return 200 <= int(resp.status) < 300
        except Exception:
            return False

    # -- atendimento ------------------------------------------------------
    def _estado_de(self, rota):
        f = self._fornecedor
        if f is None:
            return None
        if callable(f):
            dados = f()
        elif rota == "/visao" and hasattr(f, "visao"):
            dados = f.visao()
        elif hasattr(f, "estado"):
            dados = f.estado()
        else:
            return None
        return dados if isinstance(dados, dict) else None

    def atender(self, metodo, caminho, cabecalhos=None):
        """Nucleo puro do atendimento: devolve (status, corpo_dict)."""
        rota = str(caminho or "").split("?", 1)[0].rstrip("/") or "/"
        if metodo != "GET":
            return 405, {"ok": False, "motivo": "metodo_nao_permitido"}
        if rota == "/saude":
            return 200, {"ok": True, "servico": "virtux-desk-api"}
        if rota not in ROTAS_ESTADO:
            return 404, {"ok": False, "motivo": "rota_desconhecida"}
        if self._autorizar is not None:
            try:
                liberado = bool(self._autorizar(_token_do_cabecalho(cabecalhos)))
            except Exception:
                liberado = False
            if not liberado:
                return 401, {"ok": False, "motivo": "nao_autorizado"}
        dados = self._estado_de(rota)
        if dados is None:
            return 503, {"ok": False, "motivo": "sem_fornecedor"}
        if _tem_segredo(dados):
            return 500, {"ok": False, "motivo": "estado_com_segredo"}
        return 200, dict(dados)

    def _montar_manipulador(self):
        executor = self

        class Manipulador(BaseHTTPRequestHandler):
            def _responder(self, metodo):
                status, corpo = executor.atender(metodo, self.path, self.headers)
                bruto = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(bruto)))
                self.end_headers()
                if metodo != "HEAD":
                    self.wfile.write(bruto)

            def do_GET(self):
                self._responder("GET")

            def do_POST(self):
                self._responder("POST")

            def do_PUT(self):
                self._responder("PUT")

            def do_DELETE(self):
                self._responder("DELETE")

            def log_message(self, *args):  # nunca registrar cabecalhos/token
                pass

        return Manipulador

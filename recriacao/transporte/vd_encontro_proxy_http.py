#!/usr/bin/env python3
"""Virtux Desk — proxy HTTP pela sinalização do encontro.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md §5.1 (família Proxy HTTP:
`HttpProxyRequest` e `HttpProxyResponse`, com método, caminho,
cabeçalhos e corpo), para o cliente alcançar serviços HTTP através da
infraestrutura do servidor de encontro, sem abrir outro canal.

O que este módulo faz, dos dois lados:

- Lado cliente (`ProxyHttpCliente`): `montar_pedido()` valida e monta
  o pedido nos campos exatos do fio (método da lista fechada, caminho
  começando em "/" e sem endereço absoluto, cabeçalhos conferidos,
  corpo em texto com teto) e guarda o identificador como pendente;
  `aplicar()` valida a `HttpProxyResponse` que volta, casa com o
  pedido pendente pelo identificador (resposta sem pedido vivo é
  recusada), consome o pendente e guarda a última resposta.
- Lado servidor (`ProxyHttpEncontro`): `executar()` valida o pedido
  com a MESMA regra do cliente e só então entrega ao executor
  injetável — quem de fato faz a chamada HTTP é de quem monta o
  servidor; sem executor, responde `executor_indisponivel`, nunca um
  resultado fingido. A resposta sai normalizada: status conferido,
  cabeçalhos com cara de segredo fora (set-cookie incluso) e corpo
  com teto; exceção do executor vira `executor_falhou`, sem vazar o
  texto da exceção.

Regras de segurança, iguais nos dois lados:

- cabeçalho com nome de segredo (authorization, cookie,
  proxy-authorization, x-api-key e afins) no PEDIDO recusa o pedido
  inteiro: credencial não viaja por este caminho;
- campo desconhecido ou com cara de segredo em qualquer nível recusa;
- método fora da lista, caminho absoluto ou com "://", cabeçalho com
  quebra de linha e corpo acima do teto recusam, sempre fechado;
- `resumo()` dos dois lados traz só contadores, sem caminho, sem
  cabeçalho e sem corpo de ninguém.

O que ele NÃO faz: não abre soquete nem faz HTTP de verdade (o
executor é injetável), não guarda pedido nem resposta em disco e não
substitui o proxy de saída SOCKS5/HTTP das conexões (vd_proxy), que é
outra peça.
"""

import itertools
import re

_CAMPOS_SEGREDO = ("senha", "password", "token", "secret", "chave",
                   "api_key", "apikey", "credencial", "authorization",
                   "cookie")
_CAMPOS_PEDIDO = frozenset({"tipo", "pedido", "metodo", "caminho",
                            "cabecalhos", "corpo"})
_CAMPOS_RESPOSTA = frozenset({"tipo", "pedido", "resultado", "status",
                              "cabecalhos", "corpo"})
_METODOS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE",
                      "OPTIONS"})
_NOME_CABECALHO = re.compile(r"^[A-Za-z0-9!#$%&'*+\-.^_`|~]+$")
_MAX_CAMINHO = 2048
_MAX_CABECALHOS = 50
_MAX_VALOR_CABECALHO = 4096
_MAX_CORPO_PEDIDO = 65536
_MAX_CORPO_RESPOSTA = 262144


def _tem_cara_de_segredo(mensagem):
    if isinstance(mensagem, dict):
        return any(
            any(trecho in str(chave).lower() for trecho in _CAMPOS_SEGREDO)
            or _tem_cara_de_segredo(valor)
            for chave, valor in mensagem.items())
    if isinstance(mensagem, (list, tuple)):
        return any(_tem_cara_de_segredo(item) for item in mensagem)
    return False


def _cabecalhos_validos(cabecalhos, *, resposta=False):
    """Normaliza {nome: valor} com nomes em minúsculas, ou None."""
    if cabecalhos is None:
        return {}
    if not isinstance(cabecalhos, dict) or len(cabecalhos) > _MAX_CABECALHOS:
        return None
    normalizados = {}
    for nome, valor in cabecalhos.items():
        if not isinstance(nome, str) or not _NOME_CABECALHO.match(nome):
            return None
        nome_min = nome.lower()
        if any(trecho in nome_min for trecho in _CAMPOS_SEGREDO):
            if resposta:
                # Na resposta, cabeçalho sensível é descartado, não
                # derruba a resposta inteira: quem respondeu pode nem
                # saber que este caminho não carrega credencial.
                continue
            return None
        if nome_min == "set-cookie" and resposta:
            continue
        if not isinstance(valor, str) or len(valor) > _MAX_VALOR_CABECALHO:
            return None
        if "\r" in valor or "\n" in valor:
            return None
        normalizados[nome_min] = valor
    return normalizados


def validar_pedido(mensagem):
    """Valida um HttpProxyRequest. Devolve (ok, motivo, pedido)."""
    if not isinstance(mensagem, dict):
        return (False, "mensagem_invalida", None)
    if mensagem.get("tipo") not in ("HttpProxyRequest", "proxy_http"):
        return (False, "tipo_invalido", None)
    if _tem_cara_de_segredo({c: v for c, v in mensagem.items()
                             if c != "cabecalhos"}):
        return (False, "campo_de_segredo", None)
    desconhecidos = set(mensagem) - _CAMPOS_PEDIDO
    if desconhecidos:
        return (False, "campo_desconhecido", None)
    pedido_id = mensagem.get("pedido")
    if not isinstance(pedido_id, str) or not pedido_id or len(pedido_id) > 64:
        return (False, "pedido_invalido", None)
    metodo = mensagem.get("metodo")
    if metodo not in _METODOS:
        return (False, "metodo_invalido", None)
    caminho = mensagem.get("caminho")
    if not isinstance(caminho, str) or not caminho \
            or len(caminho) > _MAX_CAMINHO \
            or not caminho.startswith("/") or caminho.startswith("//") \
            or "://" in caminho or "\\" in caminho \
            or any(ord(c) < 32 or c == " " for c in caminho):
        return (False, "caminho_invalido", None)
    cabecalhos = _cabecalhos_validos(mensagem.get("cabecalhos"))
    if cabecalhos is None:
        return (False, "cabecalhos_invalidos", None)
    corpo = mensagem.get("corpo")
    if corpo is not None:
        if not isinstance(corpo, str) or len(corpo) > _MAX_CORPO_PEDIDO:
            return (False, "corpo_invalido", None)
    return (True, None, {"pedido": pedido_id, "metodo": metodo,
                         "caminho": caminho, "cabecalhos": cabecalhos,
                         "corpo": corpo})


def validar_resposta(mensagem):
    """Valida um HttpProxyResponse. Devolve (ok, motivo, resposta)."""
    if not isinstance(mensagem, dict):
        return (False, "mensagem_invalida", None)
    if mensagem.get("tipo") != "HttpProxyResponse":
        return (False, "tipo_invalido", None)
    if _tem_cara_de_segredo({c: v for c, v in mensagem.items()
                             if c != "cabecalhos"}):
        return (False, "campo_de_segredo", None)
    desconhecidos = set(mensagem) - _CAMPOS_RESPOSTA
    if desconhecidos:
        return (False, "campo_desconhecido", None)
    pedido_id = mensagem.get("pedido")
    if not isinstance(pedido_id, str) or not pedido_id or len(pedido_id) > 64:
        return (False, "pedido_invalido", None)
    resultado = mensagem.get("resultado")
    if resultado is not None:
        # Recusa do servidor: só o motivo curto, sem status nem corpo.
        if not isinstance(resultado, str) or not resultado \
                or len(resultado) > 64:
            return (False, "resultado_invalido", None)
        return (True, None, {"pedido": pedido_id, "resultado": resultado,
                             "status": None, "cabecalhos": {},
                             "corpo": None})
    status = mensagem.get("status")
    if isinstance(status, bool) or not isinstance(status, int) \
            or not 100 <= status <= 599:
        return (False, "status_invalido", None)
    cabecalhos = _cabecalhos_validos(mensagem.get("cabecalhos"),
                                      resposta=True)
    if cabecalhos is None:
        return (False, "cabecalhos_invalidos", None)
    corpo = mensagem.get("corpo")
    if corpo is not None:
        if not isinstance(corpo, str) or len(corpo) > _MAX_CORPO_RESPOSTA:
            return (False, "corpo_invalido", None)
    return (True, None, {"pedido": pedido_id, "resultado": None,
                         "status": status, "cabecalhos": cabecalhos,
                         "corpo": corpo})


class ProxyHttpCliente:
    """Lado cliente da família HttpProxy (ESPEC-02 §5.1)."""

    def __init__(self):
        self._pendentes = {}
        self._sequencia = itertools.count(1)
        self.ultima_resposta = None
        self._montados = 0
        self._respondidos = 0
        self._recusados = 0

    def montar_pedido(self, metodo, caminho, cabecalhos=None, corpo=None,
                      pedido=None):
        """Valida e monta o pedido. Devolve (ok, motivo, mensagem)."""
        if pedido is None:
            pedido = f"http-{next(self._sequencia)}"
        mensagem = {"tipo": "HttpProxyRequest", "pedido": pedido,
                    "metodo": metodo, "caminho": caminho}
        if cabecalhos is not None:
            mensagem["cabecalhos"] = cabecalhos
        if corpo is not None:
            mensagem["corpo"] = corpo
        ok, motivo, normalizado = validar_pedido(mensagem)
        if not ok:
            self._recusados += 1
            return (False, motivo, None)
        self._pendentes[normalizado["pedido"]] = normalizado
        self._montados += 1
        saida = {"tipo": "HttpProxyRequest",
                 "pedido": normalizado["pedido"],
                 "metodo": normalizado["metodo"],
                 "caminho": normalizado["caminho"],
                 "cabecalhos": dict(normalizado["cabecalhos"])}
        if normalizado["corpo"] is not None:
            saida["corpo"] = normalizado["corpo"]
        return (True, None, saida)

    def aplicar(self, mensagem):
        """Valida a resposta e casa com o pendente. (ok, motivo, resp)."""
        ok, motivo, resposta = validar_resposta(mensagem)
        if not ok:
            self._recusados += 1
            return (False, motivo, None)
        if resposta["pedido"] not in self._pendentes:
            self._recusados += 1
            return (False, "sem_pedido_pendente", None)
        del self._pendentes[resposta["pedido"]]
        self.ultima_resposta = resposta
        self._respondidos += 1
        return (True, None, resposta)

    def esquecer(self):
        """Apaga os pendentes (fim de sessão/queda). Devolve quantos."""
        havia = len(self._pendentes)
        self._pendentes.clear()
        return havia

    def resumo(self):
        """Só contadores: nenhum caminho, cabeçalho ou corpo."""
        return {"montados": self._montados,
                "pendentes": len(self._pendentes),
                "respondidos": self._respondidos,
                "recusados": self._recusados}


class ProxyHttpEncontro:
    """Lado servidor da família HttpProxy (ESPEC-02 §5.1)."""

    def __init__(self, executor=None):
        # executor: chamável(pedido normalizado) devolvendo
        # (status, cabecalhos, corpo) ou {"status":..., "cabecalhos":...,
        # "corpo":...} — quem de fato faz a chamada HTTP.
        self._executor = executor
        self._recebidos = 0
        self._executados = 0
        self._recusados = 0

    def definir_executor(self, executor):
        self._executor = executor

    def executar(self, mensagem):
        """Valida o pedido e executa. Devolve o HttpProxyResponse."""
        self._recebidos += 1
        ok, motivo, pedido = validar_pedido(mensagem)
        if not ok:
            self._recusados += 1
            pedido_id = mensagem.get("pedido") if isinstance(mensagem, dict) else None
            resposta = {"tipo": "HttpProxyResponse", "resultado": motivo}
            if isinstance(pedido_id, str) and pedido_id:
                resposta["pedido"] = pedido_id
            return resposta
        if self._executor is None:
            self._recusados += 1
            return {"tipo": "HttpProxyResponse", "pedido": pedido["pedido"],
                    "resultado": "executor_indisponivel"}
        try:
            bruto = self._executor(dict(pedido))
        except Exception:
            self._recusados += 1
            return {"tipo": "HttpProxyResponse", "pedido": pedido["pedido"],
                    "resultado": "executor_falhou"}
        if isinstance(bruto, dict):
            status = bruto.get("status")
            cabecalhos = bruto.get("cabecalhos")
            corpo = bruto.get("corpo")
        elif isinstance(bruto, (tuple, list)) and len(bruto) == 3:
            status, cabecalhos, corpo = bruto
        else:
            self._recusados += 1
            return {"tipo": "HttpProxyResponse", "pedido": pedido["pedido"],
                    "resultado": "resposta_do_executor_invalida"}
        resposta = {"tipo": "HttpProxyResponse", "pedido": pedido["pedido"],
                    "status": status, "cabecalhos": cabecalhos,
                    "corpo": corpo}
        ok, motivo, normalizada = validar_resposta(resposta)
        if not ok:
            self._recusados += 1
            return {"tipo": "HttpProxyResponse", "pedido": pedido["pedido"],
                    "resultado": motivo}
        self._executados += 1
        saida = {"tipo": "HttpProxyResponse", "pedido": pedido["pedido"],
                 "status": normalizada["status"],
                 "cabecalhos": normalizada["cabecalhos"]}
        if normalizada["corpo"] is not None:
            saida["corpo"] = normalizada["corpo"]
        return saida

    def resumo(self):
        """Só contadores: nenhum caminho, cabeçalho ou corpo."""
        return {"recebidos": self._recebidos,
                "executados": self._executados,
                "recusados": self._recusados}

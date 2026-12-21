#!/usr/bin/env python3
"""Virtux Desk — entrada da sessão ligada ao serviço de entrada.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§4): os eventos de entrada chegam do controlador como mensagens e o
serviço de entrada do host traduz e injeta — mouse absoluto ou
relativo, botões, rolagem nos dois eixos, tecla por código ou por
caractere com modificadores e travas sincronizados, e sequências de
texto. Tecla presa é solta pelo vigia e tudo é solto ao encerrar.

O que este módulo faz:

- ``EntradaSessao``: adaptador entre a mensagem ``entrada`` da sessão
  (``recriacao/servidor/vd_servidor_sessao.py``) e o ``ServicoEntrada``
  da captura (``recriacao/captura/vd_injecao.py``). A sessão só chama
  ``receber(msg)``; a forma do fio, a validação e a conversão pros
  eventos do serviço moram aqui.
- Forma do fio: ``{"tipo": "entrada", "evento": {...}}`` com
  ``evento["tipo_evento"]`` em ``mouse_mover``, ``mouse_botao``,
  ``mouse_rolar``, ``tecla``, ``texto``, ``toque`` ou ``caneta``.
  Toque e caneta (TouchEvent/PointerDeviceEvent da ESPEC-02 §5.2)
  não existiam: caíam em tipo desconhecido e eram recusados, mesmo
  com a sessão ativa e a permissão de teclado valendo. Inteiro precisa ser inteiro
  (bool não vale), texto precisa ser texto, lista de modificadores/
  travas só com textos, e campo com cara de segredo em qualquer nível
  do evento recusa o evento inteiro antes de injetar qualquer coisa.
- ``texto`` tem teto de 4096 caracteres; evento desconhecido, campo
  faltando ou valor fora da forma devolve ``False`` e conta como
  recusado — nada é injetado pela metade.
- ``ajustar_permissoes(teclado)`` repassa a grade da sessão pro
  serviço: tirar o teclado solta as teclas apertadas na hora (o
  serviço já faz isso em ``definir_permissoes``), sem matar o mouse.
- ``encerrar_sessao()`` e ``soltar_tudo()`` delegam ao serviço: o que
  estava apertado é solto, porque nenhum "soltar" chega depois do fim.
- ``vigia()`` delega ao vigia do serviço (tecla/botão preso há tempo
  demais é solto) pra sessão chamar no seu laço.
- ``visao()`` só com contadores e com os nomes do que está apertado
  agora (nome de tecla/botão não é segredo).

O que ele NÃO faz: não injeta de verdade (isso é do backend do
``ServicoEntrada``), não decide permissão nem assinatura de serviço
(isso é da sessão) e não abre transporte.
"""

from __future__ import annotations

TIPOS_EVENTO = ("mouse_mover", "mouse_botao", "mouse_rolar",
                "tecla", "texto", "toque", "caneta")

FASES_TOQUE = ("iniciar", "mover", "encerrar", "cancelar")

TETO_TEXTO = 4096

_PALAVRAS_SEGREDO = ("chave", "senha", "token", "segredo", "secret",
                     "password", "api_key", "apikey", "credencial")


def _tem_segredo(valor):
    """True se algum campo, em qualquer nível, tem cara de segredo."""
    if isinstance(valor, dict):
        for chave, item in valor.items():
            nome = str(chave).lower()
            if any(p in nome for p in _PALAVRAS_SEGREDO):
                return True
            if _tem_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_segredo(item) for item in valor)
    return False


def _inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def _nomes(valor):
    """Lista de nomes (modificadores/travas) ou None se a forma erra."""
    if valor is None:
        return frozenset()
    if not isinstance(valor, (list, tuple)):
        return None
    nomes = []
    for item in valor:
        if not isinstance(item, str) or not item.strip():
            return None
        nomes.append(item.strip())
    return frozenset(nomes)


class EntradaSessao:
    """Um ``ServicoEntrada`` atrás da mensagem ``entrada`` da sessão."""

    def __init__(self, servico):
        if servico is None:
            raise ValueError("servico de entrada e obrigatorio")
        self.servico = servico
        self.aplicados = 0
        self.recusados = 0

    # ---------- fio -> serviço ----------

    def receber(self, msg):
        """Aplica um evento da mensagem ``entrada``. True se injetou.

        Forma errada, segredo ou recusa do serviço (permissão do
        serviço desligada, botão/tecla desconhecidos) devolvem False
        e contam como recusado; exceção do backend também falha
        fechado, sem propagar pra sessão.
        """
        try:
            aplicado = self._aplicar(msg)
        except Exception:
            aplicado = False
        if aplicado:
            self.aplicados += 1
        else:
            self.recusados += 1
        return bool(aplicado)

    def _aplicar(self, msg):
        if not isinstance(msg, dict):
            return False
        evento = msg.get("evento")
        if not isinstance(evento, dict) or _tem_segredo(evento):
            return False
        tipo = evento.get("tipo_evento")
        if tipo not in TIPOS_EVENTO:
            return False
        # Import tardio do vizinho, como nos demais módulos da
        # captura: quem carrega decide a ordem do sys.path.
        from vd_injecao import (ErroEntrada, EventoBotao, EventoCaneta,
                                EventoMouse, EventoRolagem, EventoTecla,
                                EventoToque)
        try:
            if tipo == "mouse_mover":
                x, y = evento.get("x", 0), evento.get("y", 0)
                dx, dy = evento.get("dx", 0), evento.get("dy", 0)
                if not all(_inteiro(v) for v in (x, y, dx, dy)):
                    return False
                relativo = evento.get("relativo", False)
                if not isinstance(relativo, bool):
                    return False
                return self.servico.mouse_mover(EventoMouse(
                    x=x, y=y, relativo=relativo, dx=dx, dy=dy))
            if tipo == "mouse_botao":
                botao, apertado = evento.get("botao"), evento.get("apertado")
                if not isinstance(botao, str) or not botao.strip():
                    return False
                if not isinstance(apertado, bool):
                    return False
                return self.servico.mouse_botao(EventoBotao(
                    botao=botao.strip(), apertado=apertado))
            if tipo == "mouse_rolar":
                vertical = evento.get("vertical", 0)
                horizontal = evento.get("horizontal", 0)
                if not (_inteiro(vertical) and _inteiro(horizontal)):
                    return False
                return self.servico.mouse_rolar(EventoRolagem(
                    vertical=vertical, horizontal=horizontal))
            if tipo == "tecla":
                apertada = evento.get("apertada")
                if not isinstance(apertada, bool):
                    return False
                codigo = evento.get("codigo", "")
                caractere = evento.get("caractere", "")
                if not isinstance(codigo, str) \
                        or not isinstance(caractere, str):
                    return False
                modificadores = _nomes(evento.get("modificadores"))
                travas = _nomes(evento.get("travas"))
                if modificadores is None or travas is None:
                    return False
                return self.servico.tecla_evento(EventoTecla(
                    apertada=apertada, codigo=codigo.strip(),
                    caractere=caractere, modificadores=modificadores,
                    travas=travas))
            if tipo == "toque":
                identificador = evento.get("identificador")
                fase = evento.get("fase")
                x, y = evento.get("x", 0), evento.get("y", 0)
                if not _inteiro(identificador) or identificador < 0:
                    return False
                if fase not in FASES_TOQUE:
                    return False
                if not (_inteiro(x) and _inteiro(y)):
                    return False
                return self.servico.toque_evento(EventoToque(
                    identificador=identificador, fase=fase, x=x, y=y))
            if tipo == "caneta":
                x, y = evento.get("x", 0), evento.get("y", 0)
                pressao = evento.get("pressao", 0)
                apertada = evento.get("apertada", False)
                inclinacao_x = evento.get("inclinacao_x", 0)
                inclinacao_y = evento.get("inclinacao_y", 0)
                borracha = evento.get("borracha", False)
                if not all(_inteiro(v) for v in
                           (x, y, pressao, inclinacao_x, inclinacao_y)):
                    return False
                if not isinstance(apertada, bool) \
                        or not isinstance(borracha, bool):
                    return False
                if not 0 <= pressao <= 1000:
                    return False
                if not (-90 <= inclinacao_x <= 90
                        and -90 <= inclinacao_y <= 90):
                    return False
                return self.servico.caneta_evento(EventoCaneta(
                    x=x, y=y, pressao=pressao, apertada=apertada,
                    inclinacao_x=inclinacao_x, inclinacao_y=inclinacao_y,
                    borracha=borracha))
            # texto
            texto = evento.get("texto")
            if not isinstance(texto, str) or not texto \
                    or len(texto) > TETO_TEXTO:
                return False
            return self.servico.digitar_texto(texto)
        except ErroEntrada:
            return False

    # ---------- política e encerramento ----------

    def ajustar_permissoes(self, teclado):
        """Repassa a grade da sessão: sem teclado, solta as teclas
        apertadas na hora; o mouse segue pelo serviço."""
        self.servico.definir_permissoes(True, bool(teclado))

    def encerrar_sessao(self):
        """Solta tudo que estava apertado; devolve os nomes soltos."""
        return list(self.servico.encerrar_sessao() or [])

    def soltar_tudo(self):
        return list(self.servico.soltar_tudo() or [])

    def vigia(self):
        """Um passo do vigia do serviço; devolve os nomes soltos."""
        return list(self.servico.vigia() or [])

    # ---------- resumo ----------

    def visao(self):
        """Resumo seguro: contadores e o que está apertado agora."""
        return {"aplicados": self.aplicados,
                "recusados": self.recusados,
                "apertados": list(self.servico.apertados())}

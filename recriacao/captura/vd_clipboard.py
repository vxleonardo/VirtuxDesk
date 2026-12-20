#!/usr/bin/env python3
"""Virtux Desk — sincronização da área de transferência (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§5): o clipboard é sincronizado nos dois sentidos, com formatos texto,
imagem e arquivos, e um marcador de dono pra não entrar em laço de eco.

Auditoria desta rodada: nenhum módulo da recriação tratava a área de
transferência — nem o lado do host nem o do controlador tinham o
serviço que a §5 descreve, embora a permissão `area_transferencia`
já exista na grade de permissões da sessão. Este módulo é o serviço
simétrico que faltava, usado dos dois lados com papéis trocados.

O que este módulo faz:

- observa o clipboard local por um backend injetável (objeto com
  `ler()`/`escrever(conteudo)`, ou par de funções); sem backend, falha
  fechado (`backend_indisponivel`);
- mudança local que não foi escrita por este serviço vira mensagem
  `clipboard` (um formato) ou `clipboard_multi` (vários formatos de
  uma vez), com sequência própria e marcador de dono;
- receber uma mensagem válida escreve no clipboard local e guarda a
  impressão do conteúdo: a observação seguinte reconhece o que ele
  mesmo escreveu e não devolve pro par (anti-eco);
- formatos: texto UTF-8, imagem por pixels BGRA e imagem PNG; quando
  o par manda os dois formatos de imagem, fica só o primeiro, pra
  não colar duplicado;
- arquivos copiados viajam como lista de caminhos na mensagem
  `clipboard_arquivos` (o conteúdo só anda quando o outro lado cola,
  pela transferência de arquivos); `encerrar_sessao()` esvazia a
  lista de arquivos, como a especificação manda;
- permissões: sincronização desligada não envia nem recebe, e o modo
  somente leitura (sem permissão de receber) bloqueia a escrita do
  que vem do par; tetos de tamanho recusam conteúdo gigante;
- o `resumo()` só traz contadores e tamanhos — nunca o conteúdo.

O que ele NÃO faz: não acessa o clipboard do sistema operacional
(isso é do backend injetável de cada plataforma, provado na máquina
real) e não transfere o conteúdo dos arquivos da lista.

Uso:
    sinc = SincronizadorClipboard(backend=backend_da_plataforma)
    for mensagem in sinc.observar():
        enviar(mensagem)          # destino: outro SincronizadorClipboard
    sinc.receber(mensagem_do_par)
"""

import hashlib

TETO_TEXTO = 1_000_000          # caracteres
TETO_IMAGEM = 16 * 1024 * 1024  # bytes de pixels ou de PNG
TETO_ARQUIVOS = 512             # caminhos na lista
TETO_CAMINHO = 1024             # caracteres por caminho
_FORMATOS_IMAGEM = ("imagem_bgra", "imagem_png")
_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial")


def _tem_cara_de_segredo(valor):
    if isinstance(valor, dict):
        return any(_tem_cara_de_segredo(k) or _tem_cara_de_segredo(v)
                   for k, v in valor.items())
    if isinstance(valor, (list, tuple)):
        return any(_tem_cara_de_segredo(v) for v in valor)
    if isinstance(valor, str):
        texto = valor.lower()
        return any(campo in texto for campo in _CAMPOS_SEGREDO)
    return False


def _impressao(conteudo):
    """Impressão curta e estável do conteúdo, sem guardar o conteúdo."""
    h = hashlib.sha256()
    for chave in sorted(conteudo):
        valor = conteudo[chave]
        h.update(chave.encode("utf-8"))
        if isinstance(valor, str):
            h.update(valor.encode("utf-8"))
        elif isinstance(valor, (bytes, bytearray)):
            h.update(bytes(valor))
        elif isinstance(valor, (list, tuple)):
            for item in valor:
                h.update(str(item).encode("utf-8"))
        else:
            h.update(repr(valor).encode("utf-8"))
    return h.hexdigest()[:16]


def _validar_conteudo(conteudo):
    """Valida e normaliza o conteúdo; devolve dict limpo ou None."""
    if not isinstance(conteudo, dict) or not conteudo:
        return None
    if _tem_cara_de_segredo(list(conteudo.keys())):
        return None
    limpo = {}
    for chave, valor in conteudo.items():
        if chave == "texto":
            if not isinstance(valor, str) or len(valor) > TETO_TEXTO:
                return None
            limpo["texto"] = valor
        elif chave == "imagem_bgra":
            if not isinstance(valor, dict):
                return None
            largura = valor.get("largura")
            altura = valor.get("altura")
            pixels = valor.get("pixels")
            if (not isinstance(largura, int) or not isinstance(altura, int)
                    or largura < 1 or altura < 1
                    or not isinstance(pixels, (bytes, bytearray))
                    or len(pixels) != largura * altura * 4
                    or len(pixels) > TETO_IMAGEM):
                return None
            limpo["imagem_bgra"] = {"largura": largura, "altura": altura,
                                    "pixels": bytes(pixels)}
        elif chave == "imagem_png":
            if (not isinstance(valor, (bytes, bytearray))
                    or not valor or len(valor) > TETO_IMAGEM
                    or not bytes(valor).startswith(b"\x89PNG")):
                return None
            limpo["imagem_png"] = bytes(valor)
        else:
            return None
    # Os dois formatos de imagem de uma vez: fica só o primeiro.
    if "imagem_bgra" in limpo and "imagem_png" in limpo:
        del limpo["imagem_png"]
    return limpo or None


def _validar_arquivos(lista):
    if not isinstance(lista, (list, tuple)) or len(lista) > TETO_ARQUIVOS:
        return None
    limpos = []
    for caminho in lista:
        if (not isinstance(caminho, str) or not caminho
                or len(caminho) > TETO_CAMINHO
                or _tem_cara_de_segredo(caminho)):
            return None
        if caminho not in limpos:
            limpos.append(caminho)
    return limpos


class BackendMemoria:
    """Backend em memória (prova local e padrão de teste)."""

    def __init__(self, inicial=None):
        self._conteudo = dict(inicial) if inicial else {}
        self.escritas = 0

    def ler(self):
        return dict(self._conteudo)

    def escrever(self, conteudo):
        self._conteudo = dict(conteudo)
        self.escritas += 1

    def definir(self, conteudo):
        """Simula o usuário copiando no aparelho local."""
        self._conteudo = dict(conteudo) if conteudo else {}


class SincronizadorClipboard:
    """Serviço simétrico de sincronização da área de transferência."""

    def __init__(self, backend=None, dono="local", pode_enviar=True,
                 pode_receber=True):
        self._backend = backend
        self._dono = str(dono) if dono else "local"
        self._pode_enviar = bool(pode_enviar)
        self._pode_receber = bool(pode_receber)
        self._sequencia = 0
        self._impressao_local = None   # último conteúdo conhecido local
        self._arquivos = []
        self._contadores = {
            "enviados": 0, "recebidos": 0, "ecos_ignorados": 0,
            "recusados": 0, "bloqueados_permissao": 0,
            "arquivos_enviados": 0, "arquivos_recebidos": 0,
        }

    # -- lado local: observar e emitir --------------------------------

    def observar(self):
        """Lê o clipboard local; mudança nova vira lista de mensagens."""
        if self._backend is None:
            self._contadores["recusados"] += 1
            return []
        try:
            bruto = self._backend.ler()
        except Exception:
            self._contadores["recusados"] += 1
            return []
        if not bruto:
            return []
        conteudo = _validar_conteudo(bruto)
        if conteudo is None:
            self._contadores["recusados"] += 1
            return []
        impressao = _impressao(conteudo)
        if impressao == self._impressao_local:
            return []
        self._impressao_local = impressao
        if not self._pode_enviar:
            self._contadores["bloqueados_permissao"] += 1
            return []
        self._sequencia += 1
        self._contadores["enviados"] += 1
        tipo = "clipboard" if len(conteudo) == 1 else "clipboard_multi"
        return [{"tipo": tipo, "dono": self._dono,
                 "sequencia": self._sequencia, "conteudo": conteudo}]

    def anunciar_arquivos(self, caminhos):
        """Emite a lista de arquivos copiados (só caminhos)."""
        lista = _validar_arquivos(caminhos)
        if lista is None:
            self._contadores["recusados"] += 1
            return []
        if lista == self._arquivos:
            return []
        self._arquivos = lista
        if not self._pode_enviar:
            self._contadores["bloqueados_permissao"] += 1
            return []
        self._sequencia += 1
        self._contadores["arquivos_enviados"] += 1
        return [{"tipo": "clipboard_arquivos", "dono": self._dono,
                 "sequencia": self._sequencia, "arquivos": list(lista)}]

    # -- lado do par: receber e aplicar -------------------------------

    def receber(self, mensagem):
        """Aplica uma mensagem do par; devolve True se aplicou."""
        if not isinstance(mensagem, dict) or _tem_cara_de_segredo(
                [k for k in mensagem if k != "conteudo"]):
            self._contadores["recusados"] += 1
            return False
        tipo = mensagem.get("tipo")
        if tipo in ("clipboard", "clipboard_multi"):
            return self._receber_conteudo(mensagem)
        if tipo == "clipboard_arquivos":
            return self._receber_arquivos(mensagem)
        if tipo == "clipboard_arquivos_limpar":
            self._arquivos = []
            return True
        self._contadores["recusados"] += 1
        return False

    def _receber_conteudo(self, mensagem):
        if mensagem.get("dono") == self._dono:
            self._contadores["ecos_ignorados"] += 1
            return False
        conteudo = _validar_conteudo(mensagem.get("conteudo"))
        if conteudo is None or self._backend is None:
            self._contadores["recusados"] += 1
            return False
        if not self._pode_receber:
            self._contadores["bloqueados_permissao"] += 1
            return False
        try:
            self._backend.escrever(conteudo)
        except Exception:
            self._contadores["recusados"] += 1
            return False
        # Marca de dono: o que acabamos de escrever não volta pro par.
        self._impressao_local = _impressao(conteudo)
        self._contadores["recebidos"] += 1
        return True

    def _receber_arquivos(self, mensagem):
        if mensagem.get("dono") == self._dono:
            self._contadores["ecos_ignorados"] += 1
            return False
        lista = _validar_arquivos(mensagem.get("arquivos"))
        if lista is None:
            self._contadores["recusados"] += 1
            return False
        if not self._pode_receber:
            self._contadores["bloqueados_permissao"] += 1
            return False
        self._arquivos = lista
        self._contadores["arquivos_recebidos"] += 1
        return True

    # -- sessão --------------------------------------------------------

    def definir_permissoes(self, pode_enviar=None, pode_receber=None):
        if pode_enviar is not None:
            self._pode_enviar = bool(pode_enviar)
        if pode_receber is not None:
            self._pode_receber = bool(pode_receber)

    def arquivos(self):
        return list(self._arquivos)

    def encerrar_sessao(self):
        """Fim da sessão: a lista de arquivos é esvaziada (ESPEC-03 §5)."""
        tinha = bool(self._arquivos)
        self._arquivos = []
        if tinha and self._pode_enviar:
            self._sequencia += 1
            return [{"tipo": "clipboard_arquivos_limpar",
                     "dono": self._dono, "sequencia": self._sequencia}]
        return []

    def resumo(self):
        resumo = dict(self._contadores)
        resumo["dono"] = self._dono
        resumo["pode_enviar"] = self._pode_enviar
        resumo["pode_receber"] = self._pode_receber
        resumo["arquivos"] = len(self._arquivos)
        resumo["sequencia"] = self._sequencia
        resumo["tem_conteudo"] = self._impressao_local is not None
        return resumo

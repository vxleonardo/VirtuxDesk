#!/usr/bin/env python3
"""Virtux Desk — gravação automática da sessão no lado do host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§1 passo 5 e §7) e branding/ESPEC-RECRIACAO-02-protocolo.md (§5.2):

- §7: quem assiste pode "gravar a sessão (lado controlador)" — esse
  lado já existe (vd_cliente_gravacao.py) — e existe também a
  "gravação automática de sessões recebidas (lado host)", com o
  host permitindo ou não a gravação: é a permissão `gravacao` da
  grade e é este módulo;
- §1 passo 5: o mesmo pacote de vídeo distribuído pode ser gravado
  em arquivo (no desenho original, WebM) quando a gravação está
  ligada.

Até esta rodada, o núcleo do host não tinha gravação nenhuma: a
permissão `gravacao` existia em PERMISSOES_TODAS dos dois lados,
mas o ServidorSessao não tinha fábrica, não gravava quadro nenhum
e o controlador nunca ficava sabendo que o host estava gravando.

Contrato (protocolo interno da recriação):
- a gravação é política do aparelho, não pedido do controlador:
  com `automatica` ligada na fábrica, ela começa sozinha quando a
  sessão ativa (a sessão só chama com a permissão `gravacao`
  concedida) e o controlador é avisado, nunca consultado;
- aviso ao controlador: {"tipo": "gravacao_host_estado",
  "gravando": true, "automatica": true, "codec": "VP9"} ao
  começar e {"tipo": "gravacao_host_estado", "gravando": false,
  "automatica": true, "codec": "VP9", "pacotes": N, "bytes": B}
  ao parar (permissão tirada, parada local do operador ou fim da
  sessão) — o estado real, com os totais, nunca um aviso de mentira;
- quadro gravado é o mesmo dict que a sessão aceitou distribuir:
  dados em bytes (ou bytearray/memoryview), codec igual ao
  negociado, seq inteira quando presente; quadro de câmera também
  entra, marcado pela fonte do próprio quadro.

Quem grava é o backend injetável: `iniciar(meta)`,
`gravar(dados, meta)` e `fechar()`. O padrão é o
BackendGravacaoSimulada, dry-run honesto: conta pacotes e bytes,
não escreve arquivo nenhum (`arquivo` é None e `modo` é
"dry_run"). A muxagem pra WebM de verdade é do FFmpeg/libvpx na
máquina do aparelho, atrás desta mesma fronteira.

Regras de falha fechada:
- sem `automatica`, nada começa sozinho: iniciar_automatica()
  devolve [] e nenhum quadro entra;
- quadro que não é dict, sem dados em bytes, vazio ou acima do
  teto (16 MB), com codec divergente do negociado ou com campo de
  cara de segredo em qualquer nível é recusado e contado, sem
  tocar no backend;
- seq repetida ou atrasada é recusada; seq que pula conta buraco;
- backend que levanta ao iniciar impede a gravação (e o aviso de
  início não sai); backend que levanta ao gravar conta a recusa e
  a gravação segue pros próximos quadros;
- tirar a permissão para na hora; devolver a permissão não religa
  sozinha — quem religa é o operador, por retomar_local();
- parar fecha o backend uma vez só; a visão só traz estado,
  codec, contadores e modo — nenhum dado de quadro sai dela.
"""

import time

_CAMPOS_SEGREDO = ("senha", "chave_api", "api_key", "token", "segredo",
                   "password", "secret", "credencial")

TETO_PACOTE_GRAVACAO = 16 * 1024 * 1024

_CODECS = ("VP8", "VP9", "AV1", "H264", "H265", "CRU")


def _tem_segredo(valor):
    if isinstance(valor, dict):
        for chave, item in valor.items():
            nome = str(chave).lower()
            if any(s in nome for s in _CAMPOS_SEGREDO):
                return True
            if _tem_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_segredo(item) for item in valor)
    return False


class BackendGravacaoSimulada:
    """Backend de referência: conta em memória, não grava arquivo."""

    modo = "dry_run"
    arquivo = None

    def __init__(self):
        self.chamadas = []
        self.fechado = False

    def iniciar(self, meta):
        self.chamadas.append(("iniciar", dict(meta)))

    def gravar(self, dados, meta):
        self.chamadas.append(("gravar", len(dados), dict(meta)))

    def fechar(self):
        self.fechado = True
        self.chamadas.append(("fechar",))


class GravacaoHost:
    """Gravação automática de uma sessão recebida, no lado do host."""

    def __init__(self, backend=None, automatica=False, relogio=None):
        self.backend = backend or BackendGravacaoSimulada()
        self.automatica = bool(automatica)
        self.relogio = relogio or time.monotonic
        self.gravando = False
        self.codec = None
        self.pacotes = 0
        self.bytes_gravados = 0
        self.buracos = 0
        self.recusados = 0
        self._ultima_seq = None
        self._inicio = None
        self._sessao = None

    @property
    def modo(self):
        return getattr(self.backend, "modo", "backend")

    @property
    def arquivo(self):
        return getattr(self.backend, "arquivo", None)

    def _aviso(self, gravando):
        msg = {"tipo": "gravacao_host_estado", "gravando": gravando,
               "automatica": self.automatica, "codec": self.codec}
        if not gravando:
            msg["pacotes"] = self.pacotes
            msg["bytes"] = self.bytes_gravados
        return msg

    def iniciar_automatica(self, sessao=None, codec=None, chroma=None):
        """Começo automático na ativação da sessão; [aviso] ou [].

        Só começa com `automatica` ligada e codec negociado válido;
        backend que levanta impede o começo e nenhum aviso sai."""
        if not self.automatica or self.gravando:
            return []
        if codec not in _CODECS:
            return []
        meta = {"sessao": sessao, "codec": codec, "chroma": chroma}
        if _tem_segredo(meta):
            return []
        try:
            self.backend.iniciar(dict(meta))
        except Exception:
            return []
        self._sessao = sessao
        self.codec = codec
        self._inicio = self.relogio()
        self._ultima_seq = None
        self.pacotes = 0
        self.bytes_gravados = 0
        self.buracos = 0
        self.gravando = True
        return [self._aviso(True)]

    def retomar_local(self):
        """Chamada local do operador: religa a gravação automática
        (por exemplo, depois de devolver a permissão). Sem
        `automatica` ou já gravando, []."""
        if self.gravando or not self.automatica or self.codec is None:
            return []
        return self.iniciar_automatica(sessao=self._sessao,
                                       codec=self.codec)

    def gravar_quadro(self, quadro):
        """Grava um quadro que a sessão aceitou distribuir.

        Devolve True quando o pacote entrou; False (contado em
        recusados) pra qualquer forma inválida, sem exceção sair."""
        if not self.gravando:
            return False
        if not isinstance(quadro, dict) or _tem_segredo(quadro):
            self.recusados += 1
            return False
        codec = quadro.get("codec") or self.codec
        if codec != self.codec:
            self.recusados += 1
            return False
        dados = quadro.get("dados", quadro.get("pixels"))
        if isinstance(dados, (bytearray, memoryview)):
            dados = bytes(dados)
        if not isinstance(dados, bytes) or not dados \
                or len(dados) > TETO_PACOTE_GRAVACAO:
            self.recusados += 1
            return False
        seq = quadro.get("seq")
        if seq is not None:
            if not isinstance(seq, int) or isinstance(seq, bool) \
                    or seq < 0:
                self.recusados += 1
                return False
            if self._ultima_seq is not None and seq <= self._ultima_seq:
                self.recusados += 1
                return False
        meta = {"seq": seq, "codec": codec,
                "monitor": quadro.get("monitor", 0),
                "fonte": quadro.get("fonte", "monitor"),
                "chave": bool(quadro.get("chave", False))}
        try:
            self.backend.gravar(dados, dict(meta))
        except Exception:
            self.recusados += 1
            return False
        if seq is not None:
            if self._ultima_seq is not None \
                    and seq > self._ultima_seq + 1:
                self.buracos += seq - self._ultima_seq - 1
            self._ultima_seq = seq
        self.pacotes += 1
        self.bytes_gravados += len(dados)
        return True

    def parar(self):
        """Para a gravação e fecha o backend uma vez; [aviso] ou []."""
        if not self.gravando:
            return []
        self.gravando = False
        try:
            self.backend.fechar()
        except Exception:
            pass
        return [self._aviso(False)]

    def ajustar_permissao(self, tem_permissao):
        """Permissão tirada para na hora; devolvida não religa."""
        if tem_permissao:
            return []
        return self.parar()

    def encerrar_sessao(self):
        """Fim da sessão: para a gravação e avisa com os totais."""
        return self.parar()

    def visao(self):
        """Resumo seguro pro gerenciador de conexões: estado,
        codec e contadores, sem nenhum dado de quadro."""
        return {"gravando": self.gravando,
                "automatica": self.automatica,
                "codec": self.codec,
                "pacotes": self.pacotes,
                "bytes": self.bytes_gravados,
                "buracos": self.buracos,
                "recusados": self.recusados,
                "modo": self.modo,
                "arquivo": self.arquivo}

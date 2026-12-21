#!/usr/bin/env python3
"""Virtux Desk — decodificador de vídeo do cliente (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §6, passo 6 da cadeia: decodificação e exibição) e
ESPEC-RECRIACAO-01-arquitetura.md (§3.1). Fica atrás da entrega de
quadros de `vd_cliente_sessao.py`: o núcleo entrega o quadro
codificado, este módulo valida, manda pro backend do codec negociado
e só entrega quadro bruto válido pra tela.

O que este módulo faz:

- aceita só o codec negociado na sessão: quadro de outro codec é
  recusado e, se o codec mudar de verdade, o backend antigo é fechado
  e um novo é criado pela fábrica injetável (troca sem derrubar a
  sessão, como manda a especificação);
- exige quadro-chave antes de qualquer quadro delta: delta sem chave
  anterior é descartado e marca `precisa_chave` (a interface pede um
  quadro-chave novo); sequência com buraco também volta a exigir
  chave, sem tentar montar quadro parcial;
- valida o pacote antes do backend: dados em bytes não vazios, teto
  de tamanho, dimensões positivas dentro do teto, chroma conhecido
  (I420/I444) e carimbo que não anda pra trás dentro da mesma troca;
- backend injetável por codec: a fábrica recebe o codec e devolve um
  objeto com `decodificar(dados, chave) -> quadro bruto` e, se tiver,
  `fechar()`. Sem fábrica pra codec comprimido (VP8/VP9/AV1/H264/
  H265), falha fechado com `backend_indisponivel` — nenhuma biblioteca
  de codec é fingida aqui; a ligação com libvpx/FFmpeg entra atrás
  dessa fábrica na máquina do prestador;
- traz um backend cru de verdade, puro, pro codec interno `CRU`
  (quadro sem compressão no formato largura/altura/BGRA deste
  módulo), útil pra prova local de ponta a ponta e pra diagnóstico:
  tamanho divergente do anunciado é recusado;
- entrega o quadro bruto por `ao_entregar(quadro)` com codec, monitor,
  dimensões, formato de pixel, sequência e carimbo; erro do backend
  invalida a referência (volta a exigir quadro-chave) e o motivo fica
  em `ultimo_erro`, sem vazar dados do pacote; falhas seguidas do
  backend até o teto (padrão 3) fecham e descartam esse backend, que
  é refeito do zero pela fábrica no próximo quadro-chave — o mesmo
  comportamento de reconstrução segura do codificador (ESPEC-03 §3
  e §9), sem derrubar a sessão nem fechar o decodificador;
- conta recebidos, entregues, descartados (sem chave, buraco, codec
  errado, inválido, backend) e trocas de codec em `resumo()`.

O que ele NÃO faz: não renderiza (a interface desenha o quadro
bruto), não negocia codec (isso é do cliente de sessão) e não abre
transporte.

Uso:
    dec = DecodificadorCliente(codec="VP9", fabrica=fabrica_real,
                               ao_entregar=tela.receber)
    dec.processar(quadro_do_cliente)   # dict do vd_cliente_sessao
    dec.fechar()
"""

import struct

CODECS_CONHECIDOS = ("VP8", "VP9", "AV1", "H264", "H265", "CRU")
CHROMAS = ("I420", "I444")
TETO_PACOTE = 16 * 1024 * 1024
TETO_LARGURA = 7680
TETO_ALTURA = 4320


def _backend_cru():
    """Backend puro do codec interno CRU: cabecalho + pixels BGRA."""
    class _Cru:
        def decodificar(self, dados, chave=False):
            if len(dados) < 4:
                raise ValueError("pacote cru curto")
            largura, altura = struct.unpack(">HH", dados[:4])
            esperado = 4 + largura * altura * 4
            if largura <= 0 or altura <= 0 or len(dados) != esperado:
                raise ValueError("tamanho cru divergente")
            return {"largura": largura, "altura": altura,
                    "formato": "BGRA", "pixels": bytes(dados[4:])}
        def fechar(self):
            pass
    return _Cru()


def montar_quadro_cru(largura, altura, pixels):
    """Monta o pacote CRU (apoio de teste/diagnostico, lado emissor)."""
    if len(pixels) != largura * altura * 4:
        raise ValueError("pixels nao batem com as dimensoes")
    return struct.pack(">HH", largura, altura) + bytes(pixels)


class DecodificadorCliente:
    def __init__(self, codec=None, fabrica=None, ao_entregar=None,
                 teto_pacote=TETO_PACOTE, teto_falhas_backend=3):
        if codec is not None and codec not in CODECS_CONHECIDOS:
            raise ValueError("codec desconhecido")
        if teto_pacote <= 0:
            raise ValueError("teto_pacote invalido")
        if (isinstance(teto_falhas_backend, bool)
                or not isinstance(teto_falhas_backend, int)
                or not 1 <= teto_falhas_backend <= 100):
            raise ValueError("teto_falhas_backend invalido")
        self.teto_falhas_backend = teto_falhas_backend
        self._falhas_backend = 0
        self.reconstrucoes = 0
        self.codec = codec
        self._fabrica = fabrica
        self.ao_entregar = ao_entregar
        self.teto_pacote = teto_pacote
        self._backend = None
        self._tem_chave = False
        self._ultima_seq = None
        self._ultimo_carimbo = None
        self.precisa_chave = True
        self.ultimo_erro = None
        self.fechado = False
        self.recebidos = 0
        self.entregues = 0
        self.descartados = {}
        self.trocas_codec = 0

    # ---------- apoio ----------
    def _descartar(self, motivo):
        self.descartados[motivo] = self.descartados.get(motivo, 0) + 1
        return None

    def _abrir_backend(self, codec):
        if codec == "CRU":
            return _backend_cru()
        if self._fabrica is None:
            return None
        try:
            return self._fabrica(codec)
        except Exception:
            return None

    def _trocar_codec(self, codec):
        if self._backend is not None:
            fechar = getattr(self._backend, "fechar", None)
            if callable(fechar):
                try:
                    fechar()
                except Exception:
                    pass
        self._backend = None
        self.codec = codec
        self._tem_chave = False
        self._ultima_seq = None
        self._ultimo_carimbo = None
        self.precisa_chave = True
        self.trocas_codec += 1

    def _registrar_falha_backend(self):
        """Conta a falha, exige chave nova e, no teto, descarta o backend."""
        self._falhas_backend += 1
        self._tem_chave = False
        self.precisa_chave = True
        if self._falhas_backend >= self.teto_falhas_backend:
            if self._backend is not None:
                fechar = getattr(self._backend, "fechar", None)
                if callable(fechar):
                    try:
                        fechar()
                    except Exception:
                        pass
            self._backend = None
            self._falhas_backend = 0
            self.reconstrucoes += 1

    # ---------- entrada ----------
    def processar(self, quadro):
        """Recebe o dict de quadro do cliente; devolve o bruto ou None."""
        if self.fechado:
            return self._descartar("fechado")
        if not isinstance(quadro, dict):
            return self._descartar("invalido")
        self.recebidos += 1
        codec = quadro.get("codec") or self.codec
        if codec not in CODECS_CONHECIDOS:
            return self._descartar("codec_desconhecido")
        if self.codec is None:
            self.codec = codec
        elif codec != self.codec:
            self._trocar_codec(codec)
        dados = quadro.get("dados", quadro.get("pacote"))
        if isinstance(dados, (bytearray, memoryview)):
            dados = bytes(dados)
        if not isinstance(dados, bytes) or not dados:
            return self._descartar("invalido")
        if len(dados) > self.teto_pacote:
            return self._descartar("acima_do_teto")
        largura = quadro.get("largura", 0) or 0
        altura = quadro.get("altura", 0) or 0
        if largura and not (0 < largura <= TETO_LARGURA):
            return self._descartar("invalido")
        if altura and not (0 < altura <= TETO_ALTURA):
            return self._descartar("invalido")
        chroma = quadro.get("chroma") or "I420"
        if chroma not in CHROMAS:
            return self._descartar("invalido")
        seq = quadro.get("seq")
        if seq is not None and self._ultima_seq is not None:
            if seq <= self._ultima_seq:
                return self._descartar("fora_de_ordem")
            if seq > self._ultima_seq + 1:
                self._tem_chave = False
                self.precisa_chave = True
                self._ultima_seq = seq
                return self._descartar("buraco_sequencia")
        carimbo = quadro.get("carimbo")
        if (carimbo is not None and self._ultimo_carimbo is not None
                and carimbo < self._ultimo_carimbo):
            return self._descartar("fora_de_ordem")
        chave = bool(quadro.get("chave", quadro.get("keyframe", False)))
        if not chave and not self._tem_chave:
            self.precisa_chave = True
            if seq is not None:
                self._ultima_seq = seq
            return self._descartar("sem_chave")
        if self._backend is None:
            self._backend = self._abrir_backend(self.codec)
            if self._backend is None:
                self.ultimo_erro = "backend_indisponivel"
                return self._descartar("backend_indisponivel")
        try:
            bruto = self._backend.decodificar(dados, chave)
        except Exception:
            self.ultimo_erro = "backend_falhou"
            self._registrar_falha_backend()
            return self._descartar("backend_falhou")
        if not isinstance(bruto, dict) or "pixels" not in bruto:
            self.ultimo_erro = "backend_falhou"
            self._registrar_falha_backend()
            return self._descartar("backend_falhou")
        if largura and bruto.get("largura", largura) != largura:
            return self._descartar("invalido")
        if altura and bruto.get("altura", altura) != altura:
            return self._descartar("invalido")
        self._falhas_backend = 0
        if chave:
            self._tem_chave = True
            self.precisa_chave = False
        if seq is not None:
            self._ultima_seq = seq
        if carimbo is not None:
            self._ultimo_carimbo = carimbo
        saida = {"codec": self.codec, "monitor": quadro.get("monitor", 0),
                 "largura": bruto.get("largura", largura),
                 "altura": bruto.get("altura", altura),
                 "formato": bruto.get("formato", "BGRA"),
                 "chroma": chroma, "pixels": bruto["pixels"],
                 "seq": seq, "carimbo": carimbo, "chave": chave}
        self.entregues += 1
        if self.ao_entregar:
            self.ao_entregar(saida)
        return saida

    def como_callback(self):
        """Adaptador pro ao_receber_quadro de vd_cliente_sessao."""
        return lambda quadro: self.processar(quadro)

    def pedir_chave(self):
        """Marca que a tela precisa de um quadro-chave novo."""
        self._tem_chave = False
        self.precisa_chave = True

    def fechar(self):
        if self._backend is not None:
            fechar = getattr(self._backend, "fechar", None)
            if callable(fechar):
                try:
                    fechar()
                except Exception:
                    pass
        self._backend = None
        self.fechado = True

    def resumo(self):
        return {"codec": self.codec, "recebidos": self.recebidos,
                "entregues": self.entregues,
                "descartados": dict(self.descartados),
                "trocas_codec": self.trocas_codec,
                "falhas_backend": self._falhas_backend,
                "teto_falhas_backend": self.teto_falhas_backend,
                "reconstrucoes": self.reconstrucoes,
                "precisa_chave": self.precisa_chave,
                "ultimo_erro": self.ultimo_erro,
                "fechado": self.fechado}

#!/usr/bin/env python3
"""Virtux Desk — backends reais (FFmpeg/libvpx/libopus) do cliente (recriado).

Codigo novo e original, em Python puro (biblioteca padrao), escrito a
partir das especificacoes branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §6) e da documentacao do FFmpeg (ffmpeg.org/ffmpeg-all.html:
decodificadores libvpx/libopus, rawvideo e pcm_s16le). E a fabrica que
faltava atras do DecodificadorCliente (vd_cliente_decodificador.py) e
do TocadorAudioCliente (vd_cliente_audio.py).

O que este modulo faz:

- video: FabricaVideoReal(codec) devolve backend com
  decodificar(dados, chave) -> {"largura","altura","formato":"BGRA",
  "pixels"} no contrato do decodificador. Monta o comando FFmpeg de
  decodificacao por codec (VP8/VP9 -> libvpx, AV1 -> libsvtav1/
  libdav1d, H264/H265 nativos), saida rawvideo; o executor injetavel
  devolve (largura, altura, i420) e este modulo converte I420 pra
  BGRA em Python puro (BT.601 faixa limitada, dimensao impar
  recusada pro 4:2:0, pixels divergentes recusados);
- audio: FabricaAudioReal("OPUS") devolve backend com
  decodificar(dados) -> {"taxa","canais","pcm_hex"} e
  ocultar(taxa, canais, amostras) em silencio, no contrato do
  tocador. Monta o comando FFmpeg com decodificador libopus e saida
  pcm_s16le; taxa fora de TAXAS e canal fora de 1/2 recusados;
- camada baixa injetavel nos dois: o executor padrao procura o
  ffmpeg no PATH e, sem ele ou sem o processo persistente ligado,
  levanta CodecIndisponivel — falha fechado, nenhum pacote/quadro/
  amostra e fingido. A prova com FFmpeg de verdade fica pra maquina
  do prestador;
- fechar() idempotente nas fabricas e nos backends (cada backend
  fecha uma unica vez); pacote vazio ou acima do teto recusado.

O que ele NAO faz: nao decide chave nem sequencia (isso e do
DecodificadorCliente), nao faz jitter nem volume (isso e do
TocadorAudioCliente), nao renderiza e nao abre transporte.

Uso:
    dec = DecodificadorCliente(codec="VP9", fabrica=FabricaVideoReal())
    toc = TocadorAudioCliente(fabrica=FabricaAudioReal())
"""

import shutil

CODEC_VIDEO_FFMPEG = {"VP8": "libvpx", "VP9": "libvpx-vp9",
                      "AV1": "libdav1d", "H264": "h264", "H265": "hevc"}
TAXAS_AUDIO = (8000, 12000, 16000, 24000, 48000)
TETO_PACOTE_VIDEO = 16 * 1024 * 1024
TETO_PACOTE_AUDIO = 64 * 1024


class CodecIndisponivel(RuntimeError):
    pass


def _clamp(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def converter_i420_para_bgra(i420, largura, altura):
    """I420 (BT.601 limitado) -> BGRA. Exige dimensoes pares."""
    if largura <= 0 or altura <= 0 or largura % 2 or altura % 2:
        raise ValueError("dimensao invalida pro 4:2:0")
    esperado = largura * altura * 3 // 2
    if not isinstance(i420, (bytes, bytearray)) or len(i420) != esperado:
        raise ValueError("pixels divergentes")
    n = largura * altura
    y_plano = i420[:n]
    meia_l = largura // 2
    u_plano = i420[n:n + meia_l * (altura // 2)]
    v_plano = i420[n + meia_l * (altura // 2):]
    out = bytearray(n * 4)
    for linha in range(altura):
        base = linha * largura
        cbase = (linha // 2) * meia_l
        for col in range(largura):
            yy = y_plano[base + col] - 16
            j = cbase + col // 2
            du = u_plano[j] - 128
            dv = v_plano[j] - 128
            r = (298 * yy + 409 * dv + 128) >> 8
            g = (298 * yy - 100 * du - 208 * dv + 128) >> 8
            b = (298 * yy + 516 * du + 128) >> 8
            i = (base + col) * 4
            out[i] = _clamp(b); out[i + 1] = _clamp(g)
            out[i + 2] = _clamp(r); out[i + 3] = 255
    return bytes(out)


def montar_comando_video(codec, executavel="ffmpeg"):
    if codec not in CODEC_VIDEO_FFMPEG:
        raise ValueError("codec de video sem backend ffmpeg")
    return [executavel, "-hide_banner", "-loglevel", "error",
            "-c:v", CODEC_VIDEO_FFMPEG[codec], "-i", "-",
            "-an", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"]


def montar_comando_audio(codec="OPUS", taxa=48000, canais=2,
                         executavel="ffmpeg"):
    if codec != "OPUS":
        raise ValueError("codec de audio sem backend ffmpeg")
    if taxa not in TAXAS_AUDIO:
        raise ValueError("taxa de audio invalida")
    if canais not in (1, 2):
        raise ValueError("canais invalidos")
    return [executavel, "-hide_banner", "-loglevel", "error",
            "-c:a", "libopus", "-i", "-", "-vn",
            "-f", "s16le", "-ar", str(taxa), "-ac", str(canais), "-"]


def _executor_video_padrao(comando, dados, chave):
    if shutil.which(comando[0]) is None:
        raise CodecIndisponivel("ffmpeg nao encontrado")
    raise CodecIndisponivel("executor persistente nao ligado")


def _executor_audio_padrao(comando, dados, taxa, canais):
    if shutil.which(comando[0]) is None:
        raise CodecIndisponivel("ffmpeg nao encontrado")
    raise CodecIndisponivel("executor persistente nao ligado")


class _BackendVideo:
    def __init__(self, codec, executor, executavel="ffmpeg"):
        self.codec = codec
        self._executor = executor
        self._comando = montar_comando_video(codec, executavel)
        self._fechado = False
        self.decodificados = 0

    def decodificar(self, dados, chave=False):
        if self._fechado:
            raise CodecIndisponivel("backend fechado")
        if not isinstance(dados, (bytes, bytearray)) or not dados:
            raise ValueError("pacote vazio")
        if len(dados) > TETO_PACOTE_VIDEO:
            raise ValueError("pacote acima do teto")
        largura, altura, i420 = self._executor(
            list(self._comando), bytes(dados), bool(chave))
        pixels = converter_i420_para_bgra(i420, int(largura), int(altura))
        self.decodificados += 1
        return {"largura": int(largura), "altura": int(altura),
                "formato": "BGRA", "pixels": pixels}

    def fechar(self):
        self._fechado = True


class FabricaVideoReal:
    """Fabrica pro DecodificadorCliente: fabrica(codec) -> backend."""

    def __init__(self, executor=None, executavel="ffmpeg"):
        self._executor = executor or _executor_video_padrao
        self._executavel = executavel
        self._backends = []
        self._fechada = False

    def __call__(self, codec):
        if self._fechada:
            raise CodecIndisponivel("fabrica fechada")
        if codec not in CODEC_VIDEO_FFMPEG:
            raise ValueError("codec de video sem backend ffmpeg")
        backend = _BackendVideo(codec, self._executor, self._executavel)
        self._backends.append(backend)
        return backend

    def fechar(self):
        if self._fechada:
            return
        self._fechada = True
        for b in self._backends:
            b.fechar()
        self._backends.clear()


class _BackendAudio:
    def __init__(self, executor, executavel="ffmpeg"):
        self.codec = "OPUS"
        self._executor = executor
        self._executavel = executavel
        self._fechado = False
        self.decodificados = 0

    def decodificar(self, dados):
        if self._fechado:
            raise CodecIndisponivel("backend fechado")
        if not isinstance(dados, (bytes, bytearray)) or not dados:
            raise ValueError("pacote vazio")
        if len(dados) > TETO_PACOTE_AUDIO:
            raise ValueError("pacote acima do teto")
        # taxa/canais chegam pelo executor ligado ao formato da sessao;
        # o contrato do tocador confere contra a mensagem, entao o
        # executor devolve (taxa, canais, pcm_s16le).
        taxa, canais, pcm = self._executor(
            montar_comando_audio("OPUS", executavel=self._executavel),
            bytes(dados))
        taxa = int(taxa); canais = int(canais)
        if taxa not in TAXAS_AUDIO or canais not in (1, 2):
            raise ValueError("formato de audio divergente")
        if not isinstance(pcm, (bytes, bytearray)) \
                or len(pcm) % (2 * canais):
            raise ValueError("pcm divergente")
        self.decodificados += 1
        return {"taxa": taxa, "canais": canais, "pcm_hex": bytes(pcm).hex()}

    def ocultar(self, taxa, canais, amostras):
        if taxa not in TAXAS_AUDIO or canais not in (1, 2) \
                or not isinstance(amostras, int) or amostras <= 0:
            raise ValueError("ocultacao invalida")
        return {"taxa": taxa, "canais": canais,
                "pcm_hex": (b"\x00\x00" * canais * amostras).hex()}

    def fechar(self):
        self._fechado = True


class FabricaAudioReal:
    """Fabrica pro TocadorAudioCliente: fabrica('OPUS') -> backend."""

    def __init__(self, executor=None, executavel="ffmpeg"):
        self._executor = executor or _executor_audio_padrao
        self._executavel = executavel
        self._backends = []
        self._fechada = False

    def __call__(self, codec):
        if self._fechada:
            raise CodecIndisponivel("fabrica fechada")
        if codec != "OPUS":
            raise ValueError("codec de audio sem backend ffmpeg")
        backend = _BackendAudio(self._executor, self._executavel)
        self._backends.append(backend)
        return backend

    def fechar(self):
        if self._fechada:
            return
        self._fechada = True
        for b in self._backends:
            b.fechar()
        self._backends.clear()

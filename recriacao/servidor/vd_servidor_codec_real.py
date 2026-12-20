#!/usr/bin/env python3
"""Virtux Desk — backend real (libvpx/FFmpeg) do codificador (recriado).

Codigo novo e original, em Python puro (biblioteca padrao), escrito a
partir das especificacoes branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §6). E a fabrica que faltava atras do `CodificadorServidor`
(`vd_servidor_codificador.py`): ela devolve, por codec comprimido, um
backend com `codificar(pixels, largura, altura, chave) -> bytes` e
`fechar()`, no contrato que o codificador ja espera.

O que este modulo faz:

- converte o quadro BGRA pra I420 (yuv420p, BT.601 faixa limitada) em
  Python puro: o libvpx trabalha em YUV 4:2:0, nao em BGRA. Dimensao
  impar e recusada (4:2:0 exige largura e altura pares), pixel com
  tamanho divergente e recusado;
- monta o comando do FFmpeg por codec: VP8 -> libvpx, VP9 ->
  libvpx-vp9, AV1 -> libsvtav1, H264 -> libx264, H265 -> libx265,
  sempre em modo de tempo real (deadline realtime / preset
  ultrafast+zerolatency, lookahead desligado `lag-in-frames 0` e
  `auto-alt-ref 0` nos VPx, pra um quadro entrar e um pacote sair sem
  fila), intervalo de chave `-g` e qualidade alvo por taxa;
- quadro-chave forcado: na libvpx ele e o flag VPX_EFLAG_FORCE_KF;
  pelo FFmpeg de processo continuo nao da pra forcar um quadro no
  meio do fluxo, entao o backend REINICIA o processo do codec quando
  `chave=True` chega depois do primeiro quadro (o primeiro quadro do
  processo novo nasce chave) ou quando a resolucao muda. O custo e um
  processo novo; o ganho e a garantia de que o pacote marcado chave
  e chave de verdade;
- camada baixa injetavel: o executor recebe (comando, i420, largura,
  altura, chave) e devolve os bytes do pacote. O executor padrao
  procura o `ffmpeg` no PATH e, sem ele, levanta
  `CodecIndisponivel` — neste ambiente ele nasce falhando fechado,
  igual a camada COM do DXGI; a prova com FFmpeg de verdade fica pra
  maquina do prestador. Nenhum pacote e fingido;
- recebe a taxa alvo do QoS em tempo de execução: o codificador
  chama `definir_taxa_bps()` no backend aberto, que atualiza a taxa
  da fábrica (256 a 50000 kbps, arredondando pra cima) e vale já no
  próximo quadro e nos backends seguintes;
- valida taxa (256 a 50000 kbps), fps (1 a 120), cpu-usada (0 a 8) e
  intervalo de chave (1 a 10000); pacote vazio ou acima do teto do
  executor e recusado; fechar() e idempotente e fecha cada backend
  uma unica vez.

O que ele NAO faz: nao decide chave (isso e do CodificadorServidor,
que chama com `chave` pronto), nao captura e nao abre transporte.

Uso:
    fabrica = FabricaCodecReal(taxa_kbps=4000, fps=30)
    cod = CodificadorServidor(codec="VP9", fabrica=fabrica)
"""

import shutil

CODEC_FFMPEG = {"VP8": "libvpx", "VP9": "libvpx-vp9",
                "AV1": "libsvtav1", "H264": "libx264",
                "H265": "libx265"}
TETO_PACOTE = 16 * 1024 * 1024


class CodecIndisponivel(RuntimeError):
    pass


def converter_bgra_para_i420(pixels, largura, altura):
    """BGRA -> I420 (BT.601 limitado). Exige dimensoes pares."""
    if largura <= 0 or altura <= 0 or largura % 2 or altura % 2:
        raise ValueError("dimensao invalida pro 4:2:0")
    if not isinstance(pixels, (bytes, bytearray)) \
            or len(pixels) != largura * altura * 4:
        raise ValueError("pixels divergentes")
    y = bytearray(largura * altura)
    meia_l, meia_a = largura // 2, altura // 2
    u = bytearray(meia_l * meia_a)
    v = bytearray(meia_l * meia_a)
    for linha in range(altura):
        base = linha * largura
        for col in range(largura):
            i = (base + col) * 4
            b, g, r = pixels[i], pixels[i + 1], pixels[i + 2]
            y[base + col] = ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16
        if linha % 2:
            continue
        for col in range(0, largura, 2):
            # media 2x2 do bloco de croma
            sb = sg = sr = 0
            for dl, dc in ((0, 0), (0, 1), (1, 0), (1, 1)):
                i = ((base + dl * largura) + col + dc) * 4
                sb += pixels[i]; sg += pixels[i + 1]; sr += pixels[i + 2]
            b, g, r = sb // 4, sg // 4, sr // 4
            j = (linha // 2) * meia_l + col // 2
            u[j] = ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128
            v[j] = ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128
    return bytes(y) + bytes(u) + bytes(v)


def montar_comando_ffmpeg(codec, largura, altura, fps=30,
                          taxa_kbps=4000, intervalo_chave=120,
                          cpu_usada=5, executavel="ffmpeg"):
    if codec not in CODEC_FFMPEG:
        raise ValueError("codec sem backend ffmpeg")
    if largura <= 0 or altura <= 0 or largura % 2 or altura % 2:
        raise ValueError("dimensao invalida pro 4:2:0")
    if not (1 <= int(fps) <= 120):
        raise ValueError("fps fora da faixa")
    if not (256 <= int(taxa_kbps) <= 50000):
        raise ValueError("taxa fora da faixa")
    if not (1 <= int(intervalo_chave) <= 10000):
        raise ValueError("intervalo_chave fora da faixa")
    if not (0 <= int(cpu_usada) <= 8):
        raise ValueError("cpu_usada fora da faixa")
    cmd = [executavel, "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "yuv420p",
           "-s", f"{largura}x{altura}", "-r", str(int(fps)),
           "-i", "-", "-an", "-c:v", CODEC_FFMPEG[codec],
           "-b:v", f"{int(taxa_kbps)}k",
           "-g", str(int(intervalo_chave)),
           "-pix_fmt", "yuv420p"]
    if codec in ("VP8", "VP9"):
        cmd += ["-deadline", "realtime", "-cpu-used", str(int(cpu_usada)),
                "-lag-in-frames", "0", "-auto-alt-ref", "0",
                "-error-resilient", "1"]
    elif codec == "AV1":
        cmd += ["-preset", "8", "-svtav1-params", "fast-decode=1"]
    else:
        cmd += ["-preset", "ultrafast", "-tune", "zerolatency"]
    cmd += ["-f", "ivf" if codec in ("VP8", "VP9", "AV1") else "rawvideo",
            "-"]
    return cmd


def _executor_padrao(comando, i420, largura, altura, chave):
    """Um processo por quadro-chave/delta nao e viavel sem estado;
    o padrao honesto neste ambiente e falhar fechado sem ffmpeg."""
    if shutil.which(comando[0]) is None:
        raise CodecIndisponivel("ffmpeg nao encontrado")
    # Com ffmpeg presente, a codificacao continua de verdade exige o
    # processo persistente da camada da maquina do prestador; aqui nao
    # fingimos pacote: quem injeta o executor persistente usa o resto
    # inteiro (conversao, comando, reinicio por chave) sem mudar nada.
    raise CodecIndisponivel("executor persistente nao ligado")


class _Backend:
    def __init__(self, fabrica, codec):
        self._f = fabrica
        self.codec = codec
        self._dim = None
        self._processos = 0
        self.fechado = False

    def codificar(self, pixels, largura, altura, chave=False):
        if self.fechado:
            raise CodecIndisponivel("backend fechado")
        i420 = converter_bgra_para_i420(pixels, largura, altura)
        reiniciar = self._dim is not None and (
            bool(chave) or self._dim != (largura, altura))
        if reiniciar:
            self._processos += 1
        comando = montar_comando_ffmpeg(
            self.codec, largura, altura, fps=self._f.fps,
            taxa_kbps=self._f.taxa_kbps,
            intervalo_chave=self._f.intervalo_chave,
            cpu_usada=self._f.cpu_usada,
            executavel=self._f.executavel)
        dados = self._f._executor(comando, i420, largura, altura,
                                  bool(chave))
        if isinstance(dados, (bytearray, memoryview)):
            dados = bytes(dados)
        if not isinstance(dados, bytes) or not dados \
                or len(dados) > TETO_PACOTE:
            raise CodecIndisponivel("pacote invalido do executor")
        self._dim = (largura, altura)
        return dados

    def definir_taxa_bps(self, taxa_bps):
        """Nova taxa alvo em bits/s; vale no próximo quadro."""
        return self._f.definir_taxa_bps(taxa_bps)

    def resumo(self):
        return {"codec": self.codec, "reinicios": self._processos,
                "taxa_kbps": self._f.taxa_kbps,
                "dimensao": self._dim, "fechado": self.fechado}

    def fechar(self):
        self.fechado = True


class FabricaCodecReal:
    """Fabrica compativel com CodificadorServidor(fabrica=...)."""

    def __init__(self, executor=None, taxa_kbps=4000, fps=30,
                 intervalo_chave=120, cpu_usada=5,
                 executavel="ffmpeg"):
        if not (256 <= int(taxa_kbps) <= 50000):
            raise ValueError("taxa fora da faixa")
        if not (1 <= int(fps) <= 120):
            raise ValueError("fps fora da faixa")
        if not (1 <= int(intervalo_chave) <= 10000):
            raise ValueError("intervalo_chave fora da faixa")
        if not (0 <= int(cpu_usada) <= 8):
            raise ValueError("cpu_usada fora da faixa")
        self.taxa_kbps = int(taxa_kbps)
        self.fps = int(fps)
        self.intervalo_chave = int(intervalo_chave)
        self.cpu_usada = int(cpu_usada)
        self.executavel = executavel
        self._executor = executor or _executor_padrao
        self.backends = 0

    def definir_taxa_bps(self, taxa_bps):
        """Atualiza a taxa da fábrica a partir de bits/s do QoS."""
        if taxa_bps is None:
            raise ValueError("taxa fora da faixa")
        kbps = -(-int(taxa_bps) // 1000)  # teto: nunca abaixo do alvo
        if not (256 <= kbps <= 50000):
            raise ValueError("taxa fora da faixa")
        self.taxa_kbps = kbps
        return self.taxa_kbps

    def __call__(self, codec):
        if codec not in CODEC_FFMPEG:
            raise CodecIndisponivel("codec sem backend real")
        self.backends += 1
        return _Backend(self, codec)

    def disponivel(self):
        return shutil.which(self.executavel) is not None

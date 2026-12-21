#!/usr/bin/env python3
"""Virtux Desk — conversão de cor BGRA <-> YUV (recriada).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§1 passo 2, §3 e §9 item 2) e das fórmulas públicas de cor BT.601 em
faixa limitada (o mesmo espaço que os codificadores de vídeo usam).

É a etapa 2 do pipeline de vídeo que faltava como peça própria: a
captura entrega BGRA e todo codificador trabalha em YUV, mas a
conversão só existia embutida e só em I420 dentro dos backends reais
de codec do servidor e do cliente. Pior: a negociação da sessão
(vd_servidor_sessao) devolve chroma "I444" quando o cliente pede e o
codec é VP9, AV1 ou H265, e não havia conversor I444 em lado nenhum —
uma sessão negociada em I444 não tinha como codificar nem decodificar
naquele chroma e cairia em silêncio pro I420.

O que este módulo faz:

- `converter_bgra_para_i420`: BGRA -> planos Y + U + V com croma
  subamostrado 2x2 (média do bloco), BT.601 limitado. Exige largura e
  altura pares, como todo 4:2:0.
- `converter_bgra_para_i444`: BGRA -> planos Y + U + V em resolução
  cheia, um croma por pixel, BT.601 limitado. Sem subamostragem,
  largura e altura ímpares valem.
- `converter_i420_para_bgra` e `converter_i444_para_bgra`: o caminho
  de volta do cliente, com saturação pra 0..255 e alfa 255.
- `converter_bgra(pixels, largura, altura, croma)` e
  `converter_para_bgra(dados, largura, altura, croma)`: despacho pelo
  chroma negociado ("I420" padrão, "I444"), recusando chroma
  desconhecido — falha fechada, nunca troca em silêncio.
- `tamanho_esperado(largura, altura, croma)`, `formato_pixel_ffmpeg`
  (I420 -> "yuv420p", I444 -> "yuv444p") e `croma_suportado(codec)`
  (I444 só em VP9, AV1 e H265, espelhando a negociação da sessão).

O que ele NÃO faz: não captura, não codifica, não negocia (quem
negocia é a sessão) e não guarda quadro em arquivo ou log. O alfa do
BGRA é ignorado na ida, como nos codificadores.

Uso:
    yuv = converter_bgra(quadro.dados, quadro.largura, quadro.altura,
                         chroma_da_sessao)
    bgra = converter_para_bgra(pacote_yuv, largura, altura, chroma)
"""

CROMAS = ("I420", "I444")
CODECS_COM_I444 = ("VP9", "AV1", "H265")
_FORMATO_FFMPEG = {"I420": "yuv420p", "I444": "yuv444p"}


def _clamp(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def _validar_bgra(pixels, largura, altura):
    if not (isinstance(largura, int) and isinstance(altura, int)):
        raise ValueError("dimensao invalida")
    if largura <= 0 or altura <= 0:
        raise ValueError("dimensao invalida")
    if not isinstance(pixels, (bytes, bytearray)):
        raise ValueError("pixels divergentes")
    if len(pixels) != largura * altura * 4:
        raise ValueError("pixels divergentes")


def _validar_yuv(dados, largura, altura, croma):
    esperado = tamanho_esperado(largura, altura, croma)
    if not isinstance(dados, (bytes, bytearray)) or len(dados) != esperado:
        raise ValueError("dados yuv divergentes")
    return esperado


def tamanho_esperado(largura, altura, croma="I420"):
    """Bytes do quadro YUV: I420 = 3/2 por pixel, I444 = 3 por pixel."""
    if croma not in CROMAS:
        raise ValueError("croma desconhecido")
    if largura <= 0 or altura <= 0:
        raise ValueError("dimensao invalida")
    n = largura * altura
    if croma == "I420":
        if largura % 2 or altura % 2:
            raise ValueError("dimensao invalida pro 4:2:0")
        return n * 3 // 2
    return n * 3


def formato_pixel_ffmpeg(croma="I420"):
    if croma not in _FORMATO_FFMPEG:
        raise ValueError("croma desconhecido")
    return _FORMATO_FFMPEG[croma]


def croma_suportado(codec, croma="I420"):
    """I420 em qualquer codec; I444 só onde a sessão negocia."""
    if croma not in CROMAS:
        return False
    if croma == "I420":
        return True
    return codec in CODECS_COM_I444


def _yuv_de_rgb(r, g, b):
    y = ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16
    u = ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128
    v = ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128
    return y, u, v


def _rgb_de_yuv(yy, du, dv):
    r = (298 * yy + 409 * dv + 128) >> 8
    g = (298 * yy - 100 * du - 208 * dv + 128) >> 8
    b = (298 * yy + 516 * du + 128) >> 8
    return _clamp(r), _clamp(g), _clamp(b)


def converter_bgra_para_i420(pixels, largura, altura):
    """BGRA -> I420 (BT.601 limitado, croma = média 2x2). Pares só."""
    _validar_bgra(pixels, largura, altura)
    tamanho_esperado(largura, altura, "I420")
    y = bytearray(largura * altura)
    meia_l, meia_a = largura // 2, altura // 2
    u = bytearray(meia_l * meia_a)
    v = bytearray(meia_l * meia_a)
    for linha in range(altura):
        base = linha * largura
        for col in range(largura):
            i = (base + col) * 4
            b, g, r = pixels[i], pixels[i + 1], pixels[i + 2]
            y[base + col] = _yuv_de_rgb(r, g, b)[0]
        if linha % 2:
            continue
        for col in range(0, largura, 2):
            sb = sg = sr = 0
            for dl, dc in ((0, 0), (0, 1), (1, 0), (1, 1)):
                i = ((base + dl * largura) + col + dc) * 4
                sb += pixels[i]; sg += pixels[i + 1]; sr += pixels[i + 2]
            _, uu, vv = _yuv_de_rgb(sr // 4, sg // 4, sb // 4)
            j = (linha // 2) * meia_l + col // 2
            u[j] = uu; v[j] = vv
    return bytes(y) + bytes(u) + bytes(v)


def converter_bgra_para_i444(pixels, largura, altura):
    """BGRA -> I444 (BT.601 limitado, croma por pixel, ímpar vale)."""
    _validar_bgra(pixels, largura, altura)
    n = largura * altura
    y = bytearray(n); u = bytearray(n); v = bytearray(n)
    for pos in range(n):
        i = pos * 4
        b, g, r = pixels[i], pixels[i + 1], pixels[i + 2]
        yy, uu, vv = _yuv_de_rgb(r, g, b)
        y[pos] = yy; u[pos] = uu; v[pos] = vv
    return bytes(y) + bytes(u) + bytes(v)


def converter_i420_para_bgra(dados, largura, altura):
    """I420 (BT.601 limitado) -> BGRA. Exige dimensões pares."""
    _validar_yuv(dados, largura, altura, "I420")
    n = largura * altura
    meia_l = largura // 2
    y_plano = dados[:n]
    u_plano = dados[n:n + meia_l * (altura // 2)]
    v_plano = dados[n + meia_l * (altura // 2):]
    out = bytearray(n * 4)
    for linha in range(altura):
        base = linha * largura
        cbase = (linha // 2) * meia_l
        for col in range(largura):
            yy = y_plano[base + col] - 16
            j = cbase + col // 2
            r, g, b = _rgb_de_yuv(yy, u_plano[j] - 128, v_plano[j] - 128)
            i = (base + col) * 4
            out[i] = b; out[i + 1] = g; out[i + 2] = r; out[i + 3] = 255
    return bytes(out)


def converter_i444_para_bgra(dados, largura, altura):
    """I444 (BT.601 limitado) -> BGRA, croma por pixel."""
    _validar_yuv(dados, largura, altura, "I444")
    n = largura * altura
    y_plano = dados[:n]; u_plano = dados[n:2 * n]; v_plano = dados[2 * n:]
    out = bytearray(n * 4)
    for pos in range(n):
        r, g, b = _rgb_de_yuv(y_plano[pos] - 16,
                              u_plano[pos] - 128, v_plano[pos] - 128)
        i = pos * 4
        out[i] = b; out[i + 1] = g; out[i + 2] = r; out[i + 3] = 255
    return bytes(out)


def converter_bgra(pixels, largura, altura, croma="I420"):
    """Despacho pelo chroma negociado; desconhecido falha fechado."""
    if croma == "I420":
        return converter_bgra_para_i420(pixels, largura, altura)
    if croma == "I444":
        return converter_bgra_para_i444(pixels, largura, altura)
    raise ValueError("croma desconhecido")


def converter_para_bgra(dados, largura, altura, croma="I420"):
    if croma == "I420":
        return converter_i420_para_bgra(dados, largura, altura)
    if croma == "I444":
        return converter_i444_para_bgra(dados, largura, altura)
    raise ValueError("croma desconhecido")

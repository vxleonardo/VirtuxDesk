#!/usr/bin/env python3
"""Virtux Desk — codificador de vídeo do servidor de sessão (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §6) e ESPEC-RECRIACAO-01-arquitetura.md (§3.2). Fica atrás da
captura do lado controlado: recebe o quadro bruto BGRA que a captura
entregou, decide chave ou delta, manda pro backend do codec negociado
e devolve o pacote no formato que o cliente de sessão distribui e que
o decodificador do cliente (`vd_cliente_decodificador`) consome.

O que este módulo faz:

- valida o quadro bruto antes do backend: dimensões positivas dentro
  do teto, pixels BGRA com o tamanho exato das dimensões, carimbo que
  não anda pra trás e campo com cara de segredo recusado (o quadro é
  imagem, nunca credencial);
- decide o quadro-chave: o primeiro quadro é sempre chave, depois a
  cada `intervalo_chave` quadros entregues (padrão 120, faixa 1 a
  10000), quando `pedir_chave()` é chamado (o cliente perdeu um delta
  ou entrou agora), quando a resolução muda e quando o codec troca;
- pula quadro idêntico ao último entregue quando ele não precisa ser
  chave (`sem_mudanca`): a captura já detecta mudança por bloco, mas
  um quadro repetido que escape dela não gasta banda nem sequência;
- backend injetável por codec: a fábrica recebe o codec e devolve um
  objeto com `codificar(pixels, largura, altura, chave) -> bytes` e,
  se tiver, `fechar()`. Sem fábrica pra codec comprimido (VP8/VP9/
  AV1/H264/H265), falha fechado com `backend_indisponivel` — nenhuma
  biblioteca de codec é fingida aqui; a ligação com libvpx/FFmpeg
  entra atrás dessa fábrica na máquina do prestador;
- traz um backend cru de verdade, puro, pro codec interno `CRU`, no
  mesmo formato do decodificador (cabeçalho de largura/altura + BGRA),
  útil pra prova local de ponta a ponta e pra diagnóstico;
- numera a sequência só nos quadros entregues, sem buraco por quadro
  pulado ou recusado, e conta entregues, pulados, recusados e trocas
  de codec em `resumo()`; erro do backend fica em `ultimo_erro`, sem
  vazar pixels nem dados do quadro;
- recebe a taxa alvo do QoS por `definir_taxa(taxa_bps)` (ou
  `definir_parametros({"taxa_bps": ...})`): valida a faixa, guarda em
  `taxa_bps`, conta o ajuste e repassa pro backend aberto quando ele
  expõe `definir_taxa_bps()` — é o destino que a ligação do QoS
  (`vd_servidor_qos_ligacao`) procura; sem backend aberto, a taxa
  vale a partir do próximo backend;
- backend que falha sem parar não fica aberto pra sempre (ESPEC-03
  §1 passo 1 e §3): falhas seguidas de backend (ao abrir, ao codificar
  ou devolvendo saída inválida) contam até `teto_falhas_backend`
  (padrão 3, faixa 1 a 100); ao bater o teto, o backend é fechado e o
  serviço se reconstrói sem derrubar a sessão — codec de hardware
  (H264/H265) é desativado e o serviço reinicia em software (VP9),
  contando `quedas_software`; nos demais codecs o backend é refeito
  do zero na próxima tentativa, contando `reconstrucoes`. Sucesso
  zera a contagem de falhas seguidas e a reconstrução força um
  quadro-chave, pra quem assiste não ficar com delta órfão.

O que ele NÃO faz: não captura (a captura entrega o bruto), não
negocia codec (isso é do servidor de sessão) e não abre transporte.

Uso:
    cod = CodificadorServidor(codec="VP9", fabrica=fabrica_real)
    pacote = cod.codificar({"largura": 1920, "altura": 1080,
                            "pixels": bgra, "monitor": 0})
    cod.fechar()
"""

import hashlib
import struct

CODECS_CONHECIDOS = ("VP8", "VP9", "AV1", "H264", "H265", "CRU")
CODECS_HARDWARE = ("H264", "H265")
CODEC_SOFTWARE_PADRAO = "VP9"
CHROMAS = ("I420", "I444")
TETO_PACOTE = 16 * 1024 * 1024
TETO_LARGURA = 7680
TETO_ALTURA = 4320
_CAMPOS_SEGREDO = ("senha", "chave_api", "api_key", "token", "segredo",
                   "password", "secret")


def _tem_cara_de_segredo(quadro):
    for campo in quadro:
        nome = str(campo).lower()
        if any(s in nome for s in _CAMPOS_SEGREDO):
            return True
    return False


def _backend_cru():
    class _Cru:
        def codificar(self, pixels, largura, altura, chave=False):
            if len(pixels) != largura * altura * 4:
                raise ValueError("tamanho cru divergente")
            return struct.pack(">HH", largura, altura) + bytes(pixels)

        def fechar(self):
            pass
    return _Cru()


class CodificadorServidor:
    def __init__(self, codec="VP9", fabrica=None, intervalo_chave=120,
                 chroma="I420", teto_pacote=TETO_PACOTE, taxa_bps=None,
                 teto_falhas_backend=3):
        if codec not in CODECS_CONHECIDOS:
            raise ValueError("codec desconhecido")
        if chroma not in CHROMAS:
            raise ValueError("chroma desconhecido")
        if not (1 <= int(intervalo_chave) <= 10000):
            raise ValueError("intervalo_chave fora da faixa")
        if not (1 <= int(teto_falhas_backend) <= 100):
            raise ValueError("teto_falhas_backend fora da faixa")
        if teto_pacote <= 0:
            raise ValueError("teto_pacote invalido")
        if taxa_bps is not None and not (256_000 <= int(taxa_bps) <= 50_000_000):
            raise ValueError("taxa_bps fora da faixa")
        self.codec = codec
        self._fabrica = fabrica
        self.intervalo_chave = int(intervalo_chave)
        self.chroma = chroma
        self.teto_pacote = teto_pacote
        self._backend = None
        self._seq = 0
        self._desde_chave = None
        self._precisa_chave = True
        self._ultimo_carimbo = None
        self._ultima_dim = None
        self._ultimo_hash = None
        self.ultimo_erro = None
        self.fechado = False
        self.entregues = 0
        self.chaves = 0
        self.pulados = {}
        self.recusados = {}
        self.trocas_codec = 0
        self.taxa_bps = int(taxa_bps) if taxa_bps is not None else None
        self.ajustes_taxa = 0
        self.teto_falhas_backend = int(teto_falhas_backend)
        self._falhas_backend_seguidas = 0
        self.reconstrucoes = 0
        self.quedas_software = 0

    def _contar(self, mapa, motivo):
        mapa[motivo] = mapa.get(motivo, 0) + 1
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

    def _fechar_backend(self):
        if self._backend is not None:
            fechar = getattr(self._backend, "fechar", None)
            if callable(fechar):
                try:
                    fechar()
                except Exception:
                    pass
        self._backend = None

    def definir_taxa(self, taxa_bps):
        """Taxa alvo em bits/s vinda do QoS (faixa 256k a 50M)."""
        if taxa_bps is None or not (256_000 <= int(taxa_bps) <= 50_000_000):
            raise ValueError("taxa_bps fora da faixa")
        taxa_bps = int(taxa_bps)
        if taxa_bps == self.taxa_bps:
            return self.taxa_bps
        self.taxa_bps = taxa_bps
        self.ajustes_taxa += 1
        repassar = getattr(self._backend, "definir_taxa_bps", None)
        if callable(repassar):
            repassar(taxa_bps)
        return self.taxa_bps

    def definir_parametros(self, parametros):
        """Forma dict da ligação do QoS: exige a chave taxa_bps."""
        if not isinstance(parametros, dict) or "taxa_bps" not in parametros:
            raise ValueError("parametros sem taxa_bps")
        return self.definir_taxa(parametros["taxa_bps"])

    def _registrar_falha_backend(self, motivo):
        """Conta a falha seguida; no teto, reconstrói sem cair.

        Codec de hardware que falha sem parar é desativado e o
        serviço reinicia em software (VP9); nos outros codecs o
        backend é fechado pra ser refeito do zero. A reconstrução
        força quadro-chave e zera a contagem.
        """
        self._falhas_backend_seguidas += 1
        if self._falhas_backend_seguidas >= self.teto_falhas_backend:
            if self.codec in CODECS_HARDWARE:
                self._fechar_backend()
                self.codec = CODEC_SOFTWARE_PADRAO
                self.trocas_codec += 1
                self.quedas_software += 1
            else:
                self._fechar_backend()
                self.reconstrucoes += 1
            self._falhas_backend_seguidas = 0
            self._precisa_chave = True
            self._desde_chave = None
            self._ultimo_hash = None
        return self._contar(self.recusados, motivo)

    def pedir_chave(self):
        """O próximo quadro entregue sai como quadro-chave."""
        self._precisa_chave = True

    def trocar_codec(self, codec):
        if codec not in CODECS_CONHECIDOS:
            raise ValueError("codec desconhecido")
        if codec == self.codec and self._backend is not None:
            self._precisa_chave = True
            return
        self._fechar_backend()
        self.codec = codec
        self._precisa_chave = True
        self._desde_chave = None
        self._ultimo_hash = None
        self.trocas_codec += 1

    def codificar(self, quadro):
        """Recebe o bruto da captura; devolve o pacote ou None."""
        if self.fechado:
            return self._contar(self.recusados, "fechado")
        if not isinstance(quadro, dict) or _tem_cara_de_segredo(quadro):
            return self._contar(self.recusados, "invalido")
        largura = quadro.get("largura", 0) or 0
        altura = quadro.get("altura", 0) or 0
        if not (0 < largura <= TETO_LARGURA and 0 < altura <= TETO_ALTURA):
            return self._contar(self.recusados, "invalido")
        pixels = quadro.get("pixels", quadro.get("dados"))
        if isinstance(pixels, (bytearray, memoryview)):
            pixels = bytes(pixels)
        if not isinstance(pixels, bytes) or len(pixels) != largura * altura * 4:
            return self._contar(self.recusados, "invalido")
        carimbo = quadro.get("carimbo")
        if (carimbo is not None and self._ultimo_carimbo is not None
                and carimbo < self._ultimo_carimbo):
            return self._contar(self.recusados, "fora_de_ordem")
        dim = (largura, altura)
        if self._ultima_dim is not None and dim != self._ultima_dim:
            self._precisa_chave = True
        chave = bool(self._precisa_chave or self._desde_chave is None
                     or self._desde_chave >= self.intervalo_chave)
        digest = hashlib.sha256(pixels).digest()
        if not chave and digest == self._ultimo_hash:
            return self._contar(self.pulados, "sem_mudanca")
        if self._backend is None:
            self._backend = self._abrir_backend(self.codec)
            if self._backend is None:
                self.ultimo_erro = "backend_indisponivel"
                return self._registrar_falha_backend(
                    "backend_indisponivel")
        try:
            dados = self._backend.codificar(pixels, largura, altura, chave)
        except Exception:
            self.ultimo_erro = "backend_falhou"
            return self._registrar_falha_backend("backend_falhou")
        if isinstance(dados, (bytearray, memoryview)):
            dados = bytes(dados)
        if not isinstance(dados, bytes) or not dados:
            self.ultimo_erro = "backend_falhou"
            return self._registrar_falha_backend("backend_falhou")
        if len(dados) > self.teto_pacote:
            return self._contar(self.recusados, "acima_do_teto")
        self._falhas_backend_seguidas = 0
        self._seq += 1
        self.entregues += 1
        if chave:
            self.chaves += 1
            self._desde_chave = 0
            self._precisa_chave = False
        else:
            self._desde_chave = (self._desde_chave or 0) + 1
        self._ultima_dim = dim
        self._ultimo_hash = digest
        if carimbo is not None:
            self._ultimo_carimbo = carimbo
        return {"codec": self.codec, "dados": dados, "largura": largura,
                "altura": altura, "chroma": self.chroma,
                "monitor": quadro.get("monitor", 0), "seq": self._seq,
                "carimbo": carimbo, "chave": chave}

    def como_origem(self):
        """Adaptador: função quadro bruto -> pacote, pra captura."""
        return lambda quadro: self.codificar(quadro)

    def fechar(self):
        self._fechar_backend()
        self.fechado = True

    def resumo(self):
        return {"codec": self.codec, "entregues": self.entregues,
                "chaves": self.chaves, "pulados": dict(self.pulados),
                "recusados": dict(self.recusados),
                "trocas_codec": self.trocas_codec,
                "falhas_backend_seguidas": self._falhas_backend_seguidas,
                "teto_falhas_backend": self.teto_falhas_backend,
                "reconstrucoes": self.reconstrucoes,
                "quedas_software": self.quedas_software,
                "taxa_bps": self.taxa_bps,
                "ajustes_taxa": self.ajustes_taxa,
                "precisa_chave": self._precisa_chave,
                "ultimo_erro": self.ultimo_erro, "fechado": self.fechado}

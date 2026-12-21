#!/usr/bin/env python3
"""Virtux Desk — captura de áudio do host pra sessão (recriada).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §8): o áudio viaja em serviço próprio, separado do vídeo, em
pacotes curtos com sequência própria.

Auditoria desta rodada: o lado do controlador já consome esse canal
(`vd_cliente_audio.TocadorAudioCliente`, com fila de jitter, ligado
na sessão do cliente pela `fabrica_audio=`), e o servidor de sessão
só repassava um dict cru por `publicar_audio()` — nenhum módulo do
host produzia o pacote: não havia captura, codificação, sequência
nem validação do lado controlado. Este módulo é o produtor que
faltava, no formato exato do consumidor.

O que este módulo faz:

- lê o quadro de áudio por uma fonte injetável (objeto com
  `ler_quadro()` ou função) que devolve taxa, canais e o PCM int16
  (em bytes ou em `pcm_hex`); sem fonte, falha fechado
  (`fonte_indisponivel` contado, passo devolve None);
- codifica por uma fábrica injetável: `fabrica(codec)` devolve um
  objeto com `codificar(pcm, taxa, canais) -> bytes` e `fechar()`
  opcional. OPUS sem fábrica falha fechado
  (`backend_indisponivel`) — nenhuma biblioteca é fingida; a libopus
  de verdade entra atrás da fábrica na máquina do prestador;
- codec cru CRU embutido pra prova local: cabeçalho taxa/canais +
  PCM int16 LE, o mesmo formato que o backend cru do tocador do
  cliente decodifica — a ida e a volta se provam sem biblioteca;
- valida o quadro nos mesmos limites do consumidor: taxa em
  8000/12000/16000/24000/48000, 1 ou 2 canais, PCM alinhado ao
  canal, pacote codificado até 64 KiB; quadro vazio (silêncio sem
  amostra) não vira pacote e não avança a sequência;
- sequência própria do áudio: só avança quando um pacote sai de
  verdade; troca de taxa ou de canais no meio da sessão é recusada
  (`formato_mudou`) em vez de misturar formatos no mesmo fluxo —
  quem muda o formato abre outra captura;
- estado com campo com cara de segredo é recusado antes de codificar
  — áudio é som, nunca credencial;
- fonte ou backend que explode é contado em `resumo()` e não derruba
  o laço: o passo devolve None e o próximo passo tenta de novo;
- `fechar()` idempotente: fecha o backend uma vez só e passo depois
  disso devolve None contando `fechada`.

O que ele NÃO faz: não lê o dispositivo de som do sistema (isso é da
fonte injetável de cada plataforma, provada na máquina real), não
toca som e não abre transporte.

Uso:
    cap = CapturaAudioHost(fonte=fonte_da_plataforma, codec="OPUS",
                           fabrica_codec=fabrica_opus_real)
    pacote = cap.passo()   # dict pronto pro publicar_audio() ou None
"""

import struct

__all__ = ["CapturaAudioHost", "CODECS_AUDIO", "TAXAS"]

CODECS_AUDIO = ("OPUS", "CRU")
TAXAS = (8000, 12000, 16000, 24000, 48000)
_TETO_PACOTE = 64 * 1024
_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial")


def _tem_cara_de_segredo(valor):
    if isinstance(valor, dict):
        for chave, item in valor.items():
            nome = str(chave).lower()
            if any(m in nome for m in _CAMPOS_SEGREDO):
                return True
            if _tem_cara_de_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_cara_de_segredo(i) for i in valor)
    return False


def _inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


class _CodecCru:
    """Codec cru de prova: cabeçalho taxa/canais + PCM, sem compressão."""

    def codificar(self, pcm, taxa, canais):
        return struct.pack(">HBx", taxa, canais) + bytes(pcm)

    def fechar(self):
        pass


class CapturaAudioHost:
    """Produtor dos pacotes de áudio do host, por passo de leitura."""

    def __init__(self, fonte=None, codec="OPUS", fabrica_codec=None):
        if codec not in CODECS_AUDIO:
            raise ValueError("codec de audio desconhecido")
        self._fonte = fonte
        self._codec = codec
        self._fabrica = fabrica_codec
        self._backend = None
        self._formato = None  # (taxa, canais) do primeiro quadro válido
        self._sequencia = 0
        self._fechada = False
        self.emitidos = 0
        self.vazios = 0
        self.recusados = 0
        self.falhas = 0
        self.ultimo_erro = ""

    def _obter_backend(self):
        if self._backend is not None:
            return self._backend
        if self._codec == "CRU":
            self._backend = _CodecCru()
            return self._backend
        if self._fabrica is None:
            return None
        try:
            self._backend = self._fabrica(self._codec)
        except Exception:
            self._backend = None
        return self._backend

    def _ler_quadro(self):
        fonte = self._fonte
        if fonte is None:
            return None, "fonte_indisponivel"
        ler = getattr(fonte, "ler_quadro", None)
        try:
            quadro = ler() if callable(ler) else fonte()
        except Exception:
            return None, "fonte_falhou"
        if quadro is None:
            return None, ""  # sem quadro neste passo: silêncio do laço
        if not isinstance(quadro, dict):
            return None, "quadro_invalido"
        if _tem_cara_de_segredo(quadro):
            return None, "segredo_recusado"
        taxa = quadro.get("taxa")
        canais = quadro.get("canais")
        if not _inteiro(taxa) or taxa not in TAXAS:
            return None, "taxa_invalida"
        if not _inteiro(canais) or canais not in (1, 2):
            return None, "canais_invalidos"
        pcm = quadro.get("pcm")
        if pcm is None and isinstance(quadro.get("pcm_hex"), str):
            try:
                pcm = bytes.fromhex(quadro["pcm_hex"])
            except ValueError:
                return None, "pcm_invalido"
        if not isinstance(pcm, (bytes, bytearray)):
            return None, "pcm_invalido"
        pcm = bytes(pcm)
        if len(pcm) % (2 * canais):
            return None, "pcm_desalinhado"
        return (taxa, canais, pcm), ""

    def passo(self):
        """Um passo de captura: devolve o pacote de áudio ou None."""
        if self._fechada:
            self.ultimo_erro = "fechada"
            return None
        lido, erro = self._ler_quadro()
        if lido is None:
            if erro == "fonte_indisponivel":
                self.falhas += 1
                self.ultimo_erro = erro
            elif erro:
                self.recusados += 1
                self.ultimo_erro = erro
            return None
        taxa, canais, pcm = lido
        if not pcm:
            self.vazios += 1
            return None
        if self._formato is not None and self._formato != (taxa, canais):
            self.recusados += 1
            self.ultimo_erro = "formato_mudou"
            return None
        backend = self._obter_backend()
        if backend is None:
            self.falhas += 1
            self.ultimo_erro = "backend_indisponivel"
            return None
        try:
            dados = backend.codificar(pcm, taxa, canais)
        except Exception:
            self.falhas += 1
            self.ultimo_erro = "backend_falhou"
            return None
        if not isinstance(dados, (bytes, bytearray)) or not dados \
                or len(dados) > _TETO_PACOTE:
            self.recusados += 1
            self.ultimo_erro = "pacote_invalido"
            return None
        self._formato = (taxa, canais)
        pacote = {"codec": self._codec, "taxa": taxa, "canais": canais,
                  "sequencia": self._sequencia,
                  "dados_hex": bytes(dados).hex()}
        self._sequencia += 1
        self.emitidos += 1
        return pacote

    def fechar(self):
        if self._fechada:
            return
        self._fechada = True
        if self._backend is not None:
            fechar = getattr(self._backend, "fechar", None)
            if callable(fechar):
                try:
                    fechar()
                except Exception:
                    pass
            self._backend = None

    # Compatibilidade com o ciclo de vida das outras fábricas da sessão.
    def encerrar_sessao(self):
        self.fechar()
        return []

    def resumo(self):
        return {"codec": self._codec,
                "taxa": self._formato[0] if self._formato else None,
                "canais": self._formato[1] if self._formato else None,
                "emitidos": self.emitidos, "vazios": self.vazios,
                "recusados": self.recusados, "falhas": self.falhas,
                "proxima_sequencia": self._sequencia,
                "fechada": self._fechada,
                "ultimo_erro": self.ultimo_erro}

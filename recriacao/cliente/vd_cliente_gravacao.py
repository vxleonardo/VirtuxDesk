#!/usr/bin/env python3
"""Virtux Desk — gravação da sessão no lado controlador.

Código novo e original, escrito a partir da ESPEC-RECRIACAO-03:

- §1 passo 5: o mesmo pacote de vídeo que chega pro controlador
  pode ser gravado em arquivo quando a gravação da sessão está
  ligada (no desenho original, o arquivo final é WebM);
- §7: "gravar a sessão" é um controle do lado controlador, e o
  lado controlado (host) permite ou não a gravação — na recriação
  isso é a permissão `gravacao` das permissões efetivas da sessão;
- §6/§8: o ritmo e a troca de monitor não mudam a gravação: pacote
  de outro monitor não entra, e buraco de sequência é contado,
  nunca inventado.

O que este módulo faz, sem fingir o que não faz:

- `GravadorSessao` recebe os quadros codificados que o cliente de
  sessão já aceitou (serviço de vídeo assinado, monitor atual) e
  entrega cada pacote ao backend de gravação injetável, na ordem
  de chegada, com seq, carimbo, flag de quadro-chave e tamanho;
- backend é um objeto com `iniciar(meta)`, `gravar(dados, meta)` e
  `fechar()`. Sem backend, vale o dry-run honesto: conta pacotes e
  bytes, guarda só os metadados e não escreve arquivo nenhum —
  `resumo()["arquivo"]` é None e `resumo()["modo"]` é "dry_run";
- `BackendGravacaoArquivo` grava de verdade num arquivo local, num
  contêiner bruto próprio e simples (cabeçalho JSON por pacote,
  uma linha, seguido dos bytes do pacote): serve pra conferir e
  reproduzir o fluxo localmente. A muxagem final pra WebM é do
  FFmpeg/libvpx e fica pra máquina do prestador, atrás desta mesma
  fronteira — este módulo nunca chama um arquivo bruto de WebM;
- validação fechada: quadro que não é dict, sem dados em bytes,
  vazio ou acima do teto (16 MB), codec fora da negociação, campo
  com cara de segredo em qualquer nível do quadro ou da meta —
  tudo recusado com `ErroGravacao`, sem tocar no backend;
- sequência: a primeira vale qualquer valor; depois, seq repetida
  ou atrasada é recusada e seq que pula conta um buraco no resumo;
- `parar()` fecha o backend uma vez só e devolve o resumo seguro
  (codec, chroma, monitor, pacotes, bytes, buracos, duração pelo
  relógio injetável e modo) — nenhum dado de pacote sai do resumo.

Uso:
    grav = GravadorSessao()                      # dry-run
    grav.iniciar(sessao="abc", codec="VP9", chroma="I420",
                 monitor=0)
    grav.gravar_quadro({"codec": "VP9", "dados": b"...",
                        "seq": 1, "chave": True, "carimbo": 0})
    resumo = grav.parar()

Somente biblioteca padrão.
"""

import json
import os
import time

__all__ = ["GravadorSessao", "BackendGravacaoArquivo", "ErroGravacao",
           "TETO_PACOTE_GRAVACAO"]

TETO_PACOTE_GRAVACAO = 16 * 1024 * 1024

_CODECS = ("VP8", "VP9", "AV1", "H264", "H265", "CRU")
_CHAVES_SEGREDO = ("senha", "token", "segredo", "secret", "chave_api",
                   "api_key", "apikey", "password", "credencial")


class ErroGravacao(Exception):
    """Recusa da gravação, com o motivo em `motivo`."""

    def __init__(self, motivo):
        super().__init__(motivo)
        self.motivo = motivo


def _tem_cara_de_segredo(valor):
    if isinstance(valor, dict):
        return any(any(t in str(k).lower() for t in _CHAVES_SEGREDO)
                   or _tem_cara_de_segredo(v)
                   for k, v in valor.items())
    return False


class BackendGravacaoArquivo:
    """Backend real: contêiner bruto (cabeçalho JSON + bytes).

    Não é WebM: é o fluxo de pacotes preservado pra conferência
    local, até a muxagem com FFmpeg entrar na máquina do prestador.
    """

    def __init__(self, caminho):
        if not isinstance(caminho, str) or not caminho.strip():
            raise ErroGravacao("caminho_invalido")
        self.caminho = caminho
        self._arquivo = None

    def iniciar(self, meta):
        self._arquivo = open(self.caminho, "wb")

    def gravar(self, dados, meta):
        cab = json.dumps(meta, ensure_ascii=False,
                         sort_keys=True).encode("utf-8")
        self._arquivo.write(len(cab).to_bytes(4, "big"))
        self._arquivo.write(cab)
        self._arquivo.write(dados)

    def fechar(self):
        if self._arquivo is not None:
            self._arquivo.close()
            self._arquivo = None


class GravadorSessao:
    """Grava os pacotes de vídeo aceitos de uma sessão, se ligada."""

    def __init__(self, backend=None, relogio=None):
        self.backend = backend
        self.relogio = relogio or time.monotonic
        self.estado = "parada"  # parada | gravando | encerrada
        self._meta = None
        self._inicio = None
        self._ultima_seq = None
        self.pacotes = 0
        self.bytes_gravados = 0
        self.buracos = 0
        self.recusados = 0
        self.ultimo_erro = None

    @property
    def gravando(self):
        return self.estado == "gravando"

    def iniciar(self, sessao=None, codec=None, chroma=None, monitor=0):
        if self.estado == "gravando":
            raise ErroGravacao("gravacao_ja_ativa")
        if self.estado == "encerrada":
            raise ErroGravacao("gravacao_encerrada")
        if codec not in _CODECS:
            raise ErroGravacao("codec_invalido")
        if chroma not in (None, "I420", "I444"):
            raise ErroGravacao("chroma_invalido")
        if not isinstance(monitor, int) or isinstance(monitor, bool) \
                or monitor < 0:
            raise ErroGravacao("monitor_invalido")
        meta = {"sessao": sessao, "codec": codec, "chroma": chroma,
                "monitor": monitor}
        if _tem_cara_de_segredo(meta):
            raise ErroGravacao("campo_com_cara_de_segredo")
        if self.backend is not None:
            try:
                self.backend.iniciar(dict(meta))
            except ErroGravacao:
                raise
            except Exception as exc:
                raise ErroGravacao("backend_falhou") from exc
        self._meta = meta
        self._inicio = self.relogio()
        self._ultima_seq = None
        self.pacotes = 0
        self.bytes_gravados = 0
        self.buracos = 0
        self.estado = "gravando"
        return True

    def gravar_quadro(self, quadro):
        """Grava um pacote aceito; devolve True ou levanta ErroGravacao."""
        if not self.gravando:
            self.recusados += 1
            raise ErroGravacao("gravacao_nao_ativa")
        try:
            dados, meta = self._validar(quadro)
        except ErroGravacao:
            self.recusados += 1
            raise
        if self.backend is not None:
            try:
                self.backend.gravar(dados, dict(meta))
            except Exception as exc:
                self.recusados += 1
                self.ultimo_erro = "backend_falhou"
                raise ErroGravacao("backend_falhou") from exc
        seq = meta["seq"]
        if seq is not None and self._ultima_seq is not None:
            if seq > self._ultima_seq + 1:
                self.buracos += seq - self._ultima_seq - 1
            self._ultima_seq = max(self._ultima_seq, seq)
        elif seq is not None:
            self._ultima_seq = seq
        self.pacotes += 1
        self.bytes_gravados += len(dados)
        return True

    def _validar(self, quadro):
        if not isinstance(quadro, dict):
            raise ErroGravacao("quadro_invalido")
        if _tem_cara_de_segredo(quadro):
            raise ErroGravacao("campo_com_cara_de_segredo")
        codec = quadro.get("codec") or self._meta["codec"]
        if codec != self._meta["codec"]:
            raise ErroGravacao("codec_divergente")
        if quadro.get("monitor", self._meta["monitor"]) != self._meta["monitor"]:
            raise ErroGravacao("monitor_divergente")
        dados = quadro.get("dados", quadro.get("pacote"))
        if not isinstance(dados, (bytes, bytearray)) or not dados:
            raise ErroGravacao("dados_invalidos")
        if len(dados) > TETO_PACOTE_GRAVACAO:
            raise ErroGravacao("pacote_muito_grande")
        seq = quadro.get("seq")
        if seq is not None:
            if not isinstance(seq, int) or isinstance(seq, bool) or seq < 0:
                raise ErroGravacao("sequencia_invalida")
            if self._ultima_seq is not None and seq <= self._ultima_seq:
                raise ErroGravacao("sequencia_repetida_ou_atrasada")
        meta = {"seq": seq, "carimbo": quadro.get("carimbo"),
                "chave": bool(quadro.get("chave", False)),
                "tamanho": len(dados)}
        return bytes(dados), meta

    def parar(self):
        """Para e fecha o backend uma vez; devolve o resumo seguro."""
        if self.estado == "gravando" and self.backend is not None:
            try:
                self.backend.fechar()
            except Exception:
                self.ultimo_erro = "backend_falhou_ao_fechar"
        if self.estado == "gravando":
            self.estado = "parada"
        return self.resumo()

    def encerrar(self):
        resumo = self.parar()
        self.estado = "encerrada"
        return resumo

    def resumo(self):
        duracao = None
        if self._inicio is not None:
            duracao = round(self.relogio() - self._inicio, 3)
        arquivo = None
        if isinstance(self.backend, BackendGravacaoArquivo):
            arquivo = os.path.basename(self.backend.caminho)
        return {"gravando": self.gravando, "estado": self.estado,
                "modo": "arquivo" if isinstance(
                    self.backend, BackendGravacaoArquivo)
                else ("backend" if self.backend is not None else "dry_run"),
                "arquivo": arquivo,
                "codec": self._meta["codec"] if self._meta else None,
                "chroma": self._meta["chroma"] if self._meta else None,
                "monitor": self._meta["monitor"] if self._meta else None,
                "pacotes": self.pacotes,
                "bytes": self.bytes_gravados,
                "buracos": self.buracos,
                "recusados": self.recusados,
                "duracao_s": duracao,
                "ultimo_erro": self.ultimo_erro}

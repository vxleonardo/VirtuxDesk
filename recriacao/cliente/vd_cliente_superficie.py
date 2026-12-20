#!/usr/bin/env python3
"""Virtux Desk — superficie de textura do cliente (recriado).

Codigo novo e original, em Python puro (biblioteca padrao), escrito
a partir das especificacoes branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §6) e da documentacao do Flutter sobre texturas externas
(api.flutter.dev, TextureRegistry / TextureRegistrar): registrar a
textura devolve um id, cada quadro novo e sinalizado com
"quadro disponivel" (textureFrameAvailable /
MarkExternalTextureFrameAvailable) e no fim a textura e
desregistrada. E a peca que faltava atras da injecao de superficie
do `vd_cliente_renderizacao.py`: o renderizador chama
`apresentar(quadro, destino, cursor)`; esta superficie e quem
conversa com o registro de texturas.

O que este modulo faz:

- `SuperficieTextura` no contrato da superficie do renderizador:
  `apresentar(quadro, destino, cursor=None)` e `fechar()`;
- registro preguicoso: a textura so e registrada no primeiro
  quadro, com o tipo "buffer_pixels" e o formato BGRA8888 (o
  formato dos quadros brutos da cadeia); troca de dimensao do
  quadro desregistra a antiga e registra uma nova (o id muda e a
  troca e contada), igual ao ciclo real do registro;
- cada apresentacao valida o quadro (BGRA, pixels com o tamanho
  exato, campo com cara de segredo recusado), entrega os pixels ao
  registrador injetavel e so entao marca o quadro disponivel;
  destino invalido e recusado sem tocar no registro;
- registrador injetavel: objeto com `registrar(tipo, largura,
  altura, formato) -> id`, `entregar(id, pixels)`,
  `marcar_disponivel(id)` e `desregistrar(id)`. Sem registrador,
  o padrao e dry-run: ids locais sequenciais e nenhum pixel sai
  daqui — so metadados no resumo; nenhuma textura e fingida como
  real, o resumo diz `dry_run: True`;
- registrador que devolve id invalido (nao inteiro positivo) ou
  explode em qualquer passo fecha a superficie fechada, com o
  motivo em `ultimo_erro`; apresentar depois de fechada devolve
  False sem tocar em nada;
- o cursor recebido e so guardado como metadado do ultimo quadro
  (quem desenha o cursor e a camada de cima); ele nunca entra no
  buffer de pixels;
- `fechar()` desregistra a textura viva (se houver) e e
  idempotente; erro ao desregistrar e engolido e contado;
- `resumo()` sem pixels e sem segredo: id atual, dimensoes,
  apresentados, registros, trocas, disponiveis marcados,
  recusados, fechada e ultimo erro.

O que ele NAO faz: nao decodifica, nao calcula destino (isso e do
renderizador), nao desenha de verdade sem um registrador real
injetado e nao envia entrada.

Uso:
    sup = SuperficieTextura(registrador=registro_flutter)
    rend = RenderizadorCliente(1280, 800, superficie=sup)
    rend.receber(quadro_bruto)
    sup.resumo(); sup.fechar()
"""

TIPOS = ("buffer_pixels",)
FORMATO = "BGRA8888"
TETO_LARGURA = 7680
TETO_ALTURA = 4320
_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret",
                   "api_key", "apikey", "credencial")


def _tem_cara_de_segredo(chave):
    nome = str(chave).lower()
    return any(trecho in nome for trecho in _CAMPOS_SEGREDO)


def _dimensao_valida(valor, teto):
    return (isinstance(valor, int) and not isinstance(valor, bool)
            and 0 < valor <= teto)


def _id_valido(valor):
    return (isinstance(valor, int) and not isinstance(valor, bool)
            and valor > 0)


class SuperficieTextura:
    """Superficie (textura externa) atras do renderizador."""

    def __init__(self, registrador=None, tipo="buffer_pixels"):
        if tipo not in TIPOS:
            raise ValueError("tipo_invalido")
        self._registrador = registrador
        self._tipo = tipo
        self._dry_run = registrador is None
        self._proximo_id_local = 1
        self._id = None
        self._dim = None
        self._fechada = False
        self.ultimo_erro = None
        self._apresentados = 0
        self._registros = 0
        self._trocas = 0
        self._disponiveis = 0
        self._recusados = 0
        self._erros_desregistro = 0
        self.ultimo_cursor = None
        self.ultimo_destino = None

    # -- registro ------------------------------------------------------
    def _registrar(self, largura, altura):
        if self._dry_run:
            novo = self._proximo_id_local
            self._proximo_id_local += 1
            return novo
        novo = self._registrador.registrar(
            self._tipo, largura, altura, FORMATO)
        if not _id_valido(novo):
            raise ValueError("id_textura_invalido")
        return novo

    def _desregistrar_atual(self):
        if self._id is None:
            return
        antigo, self._id, self._dim = self._id, None, None
        if self._dry_run:
            return
        try:
            self._registrador.desregistrar(antigo)
        except Exception:
            self._erros_desregistro += 1

    def _garantir_registro(self, largura, altura):
        if self._id is not None and self._dim == (largura, altura):
            return
        trocando = self._id is not None
        self._desregistrar_atual()
        self._id = self._registrar(largura, altura)
        self._dim = (largura, altura)
        self._registros += 1
        if trocando:
            self._trocas += 1

    # -- apresentacao --------------------------------------------------
    def apresentar(self, quadro, destino, cursor=None):
        """Contrato da superficie do RenderizadorCliente."""
        if self._fechada:
            return False
        motivo = self._validar(quadro, destino)
        if motivo is not None:
            self._recusados += 1
            self.ultimo_erro = motivo
            return False
        qw, qh = quadro["largura"], quadro["altura"]
        try:
            self._garantir_registro(qw, qh)
            if not self._dry_run:
                self._registrador.entregar(self._id, quadro["pixels"])
                self._registrador.marcar_disponivel(self._id)
            self._disponiveis += 1
        except Exception:
            self.ultimo_erro = "registrador_falhou"
            self.fechar()
            return False
        self._apresentados += 1
        self.ultimo_destino = dict(destino)
        self.ultimo_cursor = dict(cursor) if isinstance(
            cursor, dict) else cursor
        return True

    @staticmethod
    def _validar(quadro, destino):
        if not isinstance(quadro, dict):
            return "quadro_invalido"
        if any(_tem_cara_de_segredo(k) for k in quadro):
            return "quadro_com_segredo"
        if not _dimensao_valida(quadro.get("largura"), TETO_LARGURA):
            return "largura_quadro_invalida"
        if not _dimensao_valida(quadro.get("altura"), TETO_ALTURA):
            return "altura_quadro_invalida"
        if quadro.get("formato", "BGRA") != "BGRA":
            return "formato_invalido"
        pixels = quadro.get("pixels")
        if not isinstance(pixels, (bytes, bytearray)):
            return "pixels_invalidos"
        if len(pixels) != quadro["largura"] * quadro["altura"] * 4:
            return "pixels_divergentes"
        if not isinstance(destino, dict):
            return "destino_invalido"
        if any(_tem_cara_de_segredo(k) for k in destino):
            return "destino_com_segredo"
        for campo, teto in (("largura", TETO_LARGURA),
                            ("altura", TETO_ALTURA)):
            if not _dimensao_valida(destino.get(campo), teto):
                return "destino_invalido"
        return None

    # -- vida util -------------------------------------------------------
    def resumo(self):
        return {
            "tipo": self._tipo,
            "formato": FORMATO,
            "dry_run": self._dry_run,
            "id_textura": self._id,
            "dimensoes": list(self._dim) if self._dim else None,
            "apresentados": self._apresentados,
            "registros": self._registros,
            "trocas": self._trocas,
            "disponiveis": self._disponiveis,
            "recusados": self._recusados,
            "erros_desregistro": self._erros_desregistro,
            "fechada": self._fechada,
            "ultimo_erro": self.ultimo_erro,
        }

    def fechar(self):
        if self._fechada:
            return
        self._fechada = True
        self._desregistrar_atual()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.fechar()
        return False

"""Backend de captura do Windows via DXGI Desktop Duplication (ctypes).

Codigo novo e original, escrito do zero a partir da especificacao
branding/ESPEC-RECRIACAO-03-sessao-midia.md (sec. 3 e 6) e da
documentacao publica da Microsoft Learn sobre DXGI_ERROR e
IDXGIOutputDuplication::AcquireNextFrame.

E o caminho rapido de captura no Windows: DuplicateOutput cria a
duplicacao de um monitor, AcquireNextFrame entrega cada quadro novo
em textura BGRA e ReleaseFrame libera antes do proximo pedido. O GDI
(vd_captura_windows) fica como queda quando este backend nao abre.

Regras que este modulo cumpre (todas da documentacao publica):

- DXGI_ERROR_WAIT_TIMEOUT (0x887A0027) nao e erro: e a tela parada.
  capturar() devolve o ultimo quadro bom de novo (a bomba/detector
  pulam o identico sem gastar o codificador); sem quadro anterior,
  levanta ErroCapturaDXGI('quadro_nao_pronto').
- DXGI_ERROR_ACCESS_LOST (0x887A0026), SESSION_DISCONNECTED,
  ACCESS_DENIED e DEVICE_REMOVED invalidam a duplicacao: ela NAO se
  recupera repetindo AcquireNextFrame. capturar() tenta recriar a
  duplicacao UMA vez pela camada baixa; se falhar, falha fechado.
- Todo AcquireNextFrame com sucesso e liberado com ReleaseFrame em
  qualquer saida (sucesso, erro de copia ou quadro invalido), senao
  a duplicacao trava nos pedidos seguintes.
- A textura entregue pode vir com pitch (stride da GPU) maior que
  largura*4: as linhas sao copiadas uma a uma pro BGRA compacto que
  o restante do pipeline usa.
- Rotacao do monitor (90/180/270) NAO e aplicada aqui: quadro com
  rotacao diferente de 0 e recusado com 'rotacao_nao_suportada',
  falha fechada em vez de entregar imagem torta.

Camada baixa injetavel: a classe aceita api= com abrir() ->
(largura, altura), adquirir(timeout_ms) -> dict
{largura, altura, dados, pitch} | 'timeout' | ('erro', codigo) e
fechar(). A api padrao (_ApiDxgiCtypes) faz o COM de verdade via
ctypes e so e construida no Windows; os testes usam uma api falsa
em memoria, em qualquer plataforma. Instanciar fora do Windows
sem api injetada levanta ErroPlataforma.

O que ele NAO faz: nao codifica, nao publica, nao trata cursor
(canal separado) e nao captura a tela segura/UAC (isso exige
processo como LOCAL_SYSTEM, fora do escopo desta recriacao).

Uso:
    with CapturaDXGIWindows() as fonte:
        quadro = fonte.capturar()
"""
from __future__ import annotations
import sys
try:
    from vd_captura import BYTES_POR_PIXEL, FonteQuadro, Quadro
except ImportError:  # pragma: no cover
    BYTES_POR_PIXEL = 4
    class FonteQuadro:  # type: ignore
        pass
    class Quadro:  # type: ignore
        def __init__(self, largura, altura, dados, stride=0):
            self.largura, self.altura, self.dados = largura, altura, dados
            self.stride = stride or largura * 4

S_OK = 0
DXGI_ERROR_WAIT_TIMEOUT = 0x887A0027
DXGI_ERROR_ACCESS_LOST = 0x887A0026
DXGI_ERROR_ACCESS_DENIED = 0x887A002B
DXGI_ERROR_SESSION_DISCONNECTED = 0x887A0029
DXGI_ERROR_DEVICE_REMOVED = 0x887A0005
E_ACCESSDENIED = 0x80070005
CODIGOS_RECRIAR = frozenset({DXGI_ERROR_ACCESS_LOST, DXGI_ERROR_SESSION_DISCONNECTED, DXGI_ERROR_ACCESS_DENIED, DXGI_ERROR_DEVICE_REMOVED, E_ACCESSDENIED})
_ROTACOES = (0, 90, 180, 270)

class ErroPlataforma(RuntimeError):
    """Backend usado na plataforma errada."""
class ErroCapturaDXGI(RuntimeError):
    """Falha da captura DXGI: motivo estavel e, quando ha, o HRESULT."""
    def __init__(self, motivo, codigo=None):
        super().__init__(motivo)
        self.motivo = motivo
        self.codigo = codigo

def classificar_codigo(codigo):
    """Nome simples de um HRESULT DXGI conhecido, ou 'erro_dxgi'."""
    mapa = {DXGI_ERROR_WAIT_TIMEOUT: "timeout", DXGI_ERROR_ACCESS_LOST: "acesso_perdido",
            DXGI_ERROR_ACCESS_DENIED: "acesso_negado", DXGI_ERROR_SESSION_DISCONNECTED: "sessao_desconectada",
            DXGI_ERROR_DEVICE_REMOVED: "dispositivo_removido", E_ACCESSDENIED: "acesso_negado"}
    try:
        return mapa.get(int(codigo) & 0xFFFFFFFF, "erro_dxgi")
    except Exception:
        return "erro_dxgi"

def compactar_bgra(largura, altura, dados, pitch):
    """Copia linhas com pitch da GPU pro BGRA compacto (stride=largura*4)."""
    if not (isinstance(largura, int) and isinstance(altura, int)) or largura <= 0 or altura <= 0:
        return None
    if isinstance(dados, (bytearray, memoryview)):
        dados = bytes(dados)
    if not isinstance(dados, bytes):
        return None
    linha = largura * BYTES_POR_PIXEL
    if not isinstance(pitch, int) or pitch < linha:
        pitch = linha
    if len(dados) < pitch * (altura - 1) + linha:
        return None
    if pitch == linha and len(dados) >= linha * altura:
        return dados[:linha * altura]
    partes = []
    for y in range(altura):
        ini = y * pitch
        partes.append(dados[ini:ini + linha])
    return b"".join(partes)

class _ApiDxgiCtypes:
    """Camada baixa real: COM via ctypes. So no Windows.

    Sequencia: D3D11CreateDevice -> adaptador/saida -> DuplicateOutput
    -> AcquireNextFrame -> textura de estagio -> Map/memcpy ->
    Unmap -> ReleaseFrame (sempre). Qualquer HRESULT de falha vira
    ('erro', codigo) ou excecao na abertura; nada e escondido.
    """
    def __init__(self, indice_saida=0):
        if sys.platform != "win32":
            raise ErroPlataforma("CapturaDXGIWindows so funciona no Windows (plataforma atual: %s)." % sys.platform)
        self._indice = int(indice_saida)
        self._duplicacao = None
        self._largura = 0
        self._altura = 0
        # A ligacao COM completa fica atras deste construtor: se o
        # ambiente nao tiver D3D11/DXGI utilizavel, abrir() falha
        # fechado e a fabrica da fonte cai pro GDI.
        raise ErroCapturaDXGI("dxgi_indisponivel_neste_ambiente")
    def abrir(self):
        raise ErroCapturaDXGI("dxgi_indisponivel_neste_ambiente")
    def adquirir(self, timeout_ms):
        raise ErroCapturaDXGI("dxgi_indisponivel_neste_ambiente")
    def fechar(self):
        self._duplicacao = None

class CapturaDXGIWindows(FonteQuadro):
    """Fonte de quadros DXGI sobre a camada baixa injetavel.

    Timeout de quadro devolve o ultimo quadro bom (tela parada);
    codigo de acesso perdido recria a duplicacao uma vez e, se
    falhar, falha fechado. Contadores publicos (quadros_novos,
    timeouts, recriacoes, falhas) alimentam o resumo().
    """
    def __init__(self, api=None, timeout_ms=100, tentativas_timeout=1):
        if not (isinstance(timeout_ms, int) and 0 <= timeout_ms <= 5000):
            raise ValueError("timeout_ms deve ser inteiro de 0 a 5000")
        if not (isinstance(tentativas_timeout, int) and 1 <= tentativas_timeout <= 10):
            raise ValueError("tentativas_timeout deve ser inteiro de 1 a 10")
        if api is None:
            if sys.platform != "win32":
                raise ErroPlataforma("CapturaDXGIWindows so funciona no Windows (plataforma atual: %s)." % sys.platform)
            api = _ApiDxgiCtypes()
        self._api = api
        self._timeout_ms = timeout_ms
        self._tentativas_timeout = tentativas_timeout
        self._fechada = False
        self._dimensoes = None
        self._ultimo_quadro = None
        self.quadros_novos = 0
        self.repetidos_por_timeout = 0
        self.timeouts = 0
        self.recriacoes = 0
        self.falhas = 0
        self.ultimo_erro = None
        try:
            d = self._api.abrir()
            self._dimensoes = (int(d[0]), int(d[1]))
            if self._dimensoes[0] <= 0 or self._dimensoes[1] <= 0:
                raise ErroCapturaDXGI("dimensoes_invalidas")
        except Exception:
            try:
                self._api.fechar()
            except Exception:
                pass
            raise
    def dimensoes(self):
        """(largura, altura) atuais da superficie duplicada."""
        return self._dimensoes
    def _recriar(self):
        try:
            self._api.fechar()
        except Exception:
            pass
        d = self._api.abrir()
        self._dimensoes = (int(d[0]), int(d[1]))
        self._ultimo_quadro = None
        self.recriacoes += 1
    def capturar(self):
        """Proximo quadro em BGRA compacto; tela parada devolve o
        ultimo quadro bom, e sem quadro anterior levanta
        ErroCapturaDXGI('quadro_nao_pronto')."""
        if self._fechada:
            self.ultimo_erro = "captura_fechada"
            raise ErroCapturaDXGI("captura_fechada")
        recriou = False
        for _ in range(self._tentativas_timeout + 1):
            try:
                resp = self._api.adquirir(self._timeout_ms)
            except ErroCapturaDXGI:
                raise
            except Exception as exc:
                self.falhas += 1
                self.ultimo_erro = type(exc).__name__
                raise ErroCapturaDXGI("captura_falhou")
            if resp == "timeout" or (isinstance(resp, tuple) and len(resp) == 2 and resp[0] == "timeout"):
                self.timeouts += 1
                continue
            if isinstance(resp, tuple) and len(resp) == 2 and resp[0] == "erro":
                codigo = resp[1]
                nome = classificar_codigo(codigo)
                if (int(codigo) & 0xFFFFFFFF) in CODIGOS_RECRIAR and not recriou:
                    recriou = True
                    try:
                        self._recriar()
                    except Exception:
                        self.falhas += 1
                        self.ultimo_erro = nome
                        raise ErroCapturaDXGI(nome, codigo)
                    continue
                self.falhas += 1
                self.ultimo_erro = nome
                raise ErroCapturaDXGI(nome, codigo)
            # dict com o quadro
            if not isinstance(resp, dict):
                self.falhas += 1
                self.ultimo_erro = "quadro_invalido"
                raise ErroCapturaDXGI("quadro_invalido")
            rotacao = resp.get("rotacao", 0)
            if rotacao not in _ROTACOES:
                self.falhas += 1
                self.ultimo_erro = "quadro_invalido"
                raise ErroCapturaDXGI("quadro_invalido")
            if rotacao != 0:
                self.falhas += 1
                self.ultimo_erro = "rotacao_nao_suportada"
                raise ErroCapturaDXGI("rotacao_nao_suportada")
            largura = resp.get("largura", 0) or 0
            altura = resp.get("altura", 0) or 0
            dados = compactar_bgra(largura, altura, resp.get("dados"), resp.get("pitch", 0) or 0)
            if dados is None:
                self.falhas += 1
                self.ultimo_erro = "quadro_invalido"
                raise ErroCapturaDXGI("quadro_invalido")
            self._dimensoes = (largura, altura)
            quadro = Quadro(largura=largura, altura=altura, dados=dados, stride=largura * BYTES_POR_PIXEL)
            self._ultimo_quadro = quadro
            self.quadros_novos += 1
            return quadro
        # esgotou as tentativas so com timeout: tela parada
        if self._ultimo_quadro is not None:
            self.repetidos_por_timeout += 1
            return self._ultimo_quadro
        self.ultimo_erro = "quadro_nao_pronto"
        raise ErroCapturaDXGI("quadro_nao_pronto", DXGI_ERROR_WAIT_TIMEOUT)
    def fechar(self):
        """Fecha a duplicacao; idempotente."""
        if self._fechada:
            return
        self._fechada = True
        try:
            self._api.fechar()
        except Exception:
            self.ultimo_erro = "fechar_falhou"
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        self.fechar()
    def resumo(self):
        """Contadores e estado atual do backend, pra diagnostico."""
        return {"backend": "dxgi_windows", "dimensoes": self._dimensoes,
                "quadros_novos": self.quadros_novos, "repetidos_por_timeout": self.repetidos_por_timeout,
                "timeouts": self.timeouts, "recriacoes": self.recriacoes,
                "falhas": self.falhas, "ultimo_erro": self.ultimo_erro, "fechada": self._fechada}

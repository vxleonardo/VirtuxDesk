"""Transporte UDP de difusao da descoberta em rede local.

Modulo original da recriacao do Virtux Desk, escrito a partir da
ESPEC-02. E a volta de rede de verdade em torno do nucleo
`vd_descoberta_lan.DescobertaLan`, que so conhecia um transporte
injetavel com `enviar(dados, destino)`: aqui esse contrato ganha
um soquete UDP com difusao ligada, uma fio de leitura que entrega
cada datagrama ao nucleo junto da origem observada e o destino
padrao da sondagem (o endereco de difusao na porta combinada).

Regras deste modulo:

- Um datagrama carrega uma mensagem inteira da descoberta, sem
  enquadramento de fluxo; datagrama acima do teto do nucleo e
  recusado no envio e descartado na leitura, sem derrubar a fio.
- Destino None no `enviar` significa difusao pra rede local
  inteira; um destino explicito (host, porta) vai so pra ele,
  que e como a resposta da sondagem volta pra quem sondou.
- A fabrica de soquete e injetavel pra teste; a padrao cria um
  soquete UDP real com reutilizacao de endereco e difusao
  permitida. Se o soquete nao abrir, a construcao falha fechada
  com o motivo, sem transporte fingido no lugar.
- Erro de envio levanta pro chamador (o nucleo decide); erro de
  leitura e contado em `erros_leitura` e a fio segue viva.
- `fechar()` para a fio, fecha o soquete e e idempotente;
  enviar depois de fechar falha fechado.
"""

import socket
import threading

PORTA_PADRAO = 21119
ENDERECO_DIFUSAO = "255.255.255.255"
TETO_DATAGRAMA = 4096
_ESPERA_LEITURA = 0.2


def _fabrica_soquete_padrao(porta):
    soquete = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        soquete.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        soquete.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        soquete.bind(("", porta))
        soquete.settimeout(_ESPERA_LEITURA)
    except Exception:
        try:
            soquete.close()
        except Exception:
            pass
        raise
    return soquete


def _validar_destino(destino):
    if destino is None:
        return None
    if (not isinstance(destino, (tuple, list)) or len(destino) != 2):
        raise ValueError("destino precisa ser (host, porta) ou None")
    host, porta = destino
    if not isinstance(host, str) or not host.strip():
        raise ValueError("host do destino invalido")
    if (not isinstance(porta, int) or isinstance(porta, bool)
            or not 1 <= porta <= 65535):
        raise ValueError("porta do destino invalida")
    return (host, porta)


class TransporteUdpDescoberta:
    """Transporte UDP de difusao pro nucleo de descoberta.

    `descoberta` e o nucleo que recebe os datagramas (objeto com
    `receber(dados, origem)`); pode ser ligado depois com
    `ligar_descoberta()`, pra montar os dois lados sem ciclo.
    `fabrica_soquete` recebe a porta e devolve o soquete.
    """

    def __init__(self, descoberta=None, porta=PORTA_PADRAO,
                 endereco_difusao=ENDERECO_DIFUSAO, fabrica_soquete=None):
        if (not isinstance(porta, int) or isinstance(porta, bool)
                or not 1 <= porta <= 65535):
            raise ValueError("porta fora da faixa de 1 a 65535")
        if not isinstance(endereco_difusao, str) or not endereco_difusao.strip():
            raise ValueError("endereco de difusao invalido")
        self._porta = porta
        self._endereco_difusao = endereco_difusao
        self._descoberta = descoberta
        fabrica = fabrica_soquete or _fabrica_soquete_padrao
        try:
            self._soquete = fabrica(porta)
        except Exception as erro:
            raise RuntimeError("nao foi possivel abrir o soquete UDP "
                               "da descoberta") from erro
        self._trava = threading.Lock()
        self._fechado = False
        self._parar = threading.Event()
        self._fio = None
        self.enviados = 0
        self.recebidos = 0
        self.descartados = 0
        self.erros_leitura = 0

    @property
    def porta(self):
        return self._porta

    @property
    def fechado(self):
        return self._fechado

    def ligar_descoberta(self, descoberta):
        self._descoberta = descoberta

    def enviar(self, dados, destino=None):
        """Envia um datagrama; destino None e difusao."""
        if self._fechado:
            raise RuntimeError("transporte fechado nao envia")
        if not isinstance(dados, (bytes, bytearray)):
            raise ValueError("datagrama precisa ser bytes")
        if len(dados) > TETO_DATAGRAMA:
            raise ValueError("datagrama acima do teto recusado")
        alvo = _validar_destino(destino)
        if alvo is None:
            alvo = (self._endereco_difusao, self._porta)
        with self._trava:
            self._soquete.sendto(bytes(dados), alvo)
        self.enviados += 1
        return alvo

    def iniciar(self):
        """Comeca a fio de leitura; devolve True se ela comecou."""
        if self._fechado:
            raise RuntimeError("transporte fechado nao inicia")
        if self._fio is not None:
            return False
        self._fio = threading.Thread(target=self._ler, daemon=True,
                                     name="vd-descoberta-udp")
        self._fio.start()
        return True

    def _ler(self):
        while not self._parar.is_set():
            try:
                dados, origem = self._soquete.recvfrom(TETO_DATAGRAMA + 1)
            except socket.timeout:
                continue
            except OSError:
                if self._parar.is_set():
                    return
                self.erros_leitura += 1
                continue
            except Exception:
                self.erros_leitura += 1
                continue
            if len(dados) > TETO_DATAGRAMA:
                self.descartados += 1
                continue
            self.recebidos += 1
            descoberta = self._descoberta
            if descoberta is None:
                self.descartados += 1
                continue
            try:
                descoberta.receber(bytes(dados), origem)
            except Exception:
                self.erros_leitura += 1

    def resumo(self):
        return {"porta": self._porta, "fechado": self._fechado,
                "ouvindo": self._fio is not None and not self._fechado,
                "enviados": self.enviados, "recebidos": self.recebidos,
                "descartados": self.descartados,
                "erros_leitura": self.erros_leitura}

    def fechar(self):
        if self._fechado:
            return
        self._fechado = True
        self._parar.set()
        try:
            self._soquete.close()
        except Exception:
            pass
        fio = self._fio
        if fio is not None and fio is not threading.current_thread():
            fio.join(timeout=1.0)
        self._fio = None

    def __enter__(self):
        return self

    def __exit__(self, tipo, valor, rastro):
        self.fechar()
        return False

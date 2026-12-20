"""Cliente de encontro (rendezvous) do Virtux Desk.

Recriação própria (método REA) a partir do comportamento descrito na
ESPEC-RECRIACAO-02: registro de chave e de presença, teste de tipo de NAT,
pedido de furo (punch hole) para conexão direta, atalho para a mesma rede
local e pedido de relay como reserva quando o direto não fecha.

Este módulo é só a **máquina de estados e a lógica de decisão**. As
mensagens são dicionários com a chave ``"tipo"`` nomeando a família da
especificação (``RegisterPk``, ``PunchHoleRequest``, ``RequestRelay`` e
assim por diante); quem transforma isso em bytes na rede é o transporte,
que entra por uma interface pequena:

- o cliente chama ``transporte.enviar(mensagem)`` para mandar;
- quem lê da rede chama ``cliente.receber(mensagem)`` para entregar a
  resposta.

Assim a lógica inteira roda e é testada com um transporte falso, sem rede.
A tentativa de conexão direta em si (TCP/UDP/IPv6/WebRTC) também fica do
lado de fora: o cliente entra no estado ``TENTANDO_DIRETO`` e espera o
resultado por ``informar_resultado_direto(...)``, como a especificação
descreve a corrida de transportes.

Somente biblioteca padrão. Implementação nova, sem cópia de código
anterior: os nomes de mensagens e os fluxos são fatos de interface.
"""

from __future__ import annotations

import enum
import uuid as _uuid
from typing import Callable, NamedTuple, Optional

try:
    import vd_addrmangle as _addrmangle
    import vd_codificacao as _codificacao
except ImportError:  # pragma: no cover - uso fora da pasta
    _addrmangle = None
    _codificacao = None

__all__ = [
    "ClienteEncontro",
    "ErroEncontro",
    "Estado",
    "NatType",
    "Transicao",
    "TransporteEncontro",
    "TransporteFalso",
]


class ErroEncontro(RuntimeError):
    """Operação chamada num estado que não a aceita, ou resposta inválida."""


class NatType(enum.Enum):
    """Tipo de NAT do aparelho, como a especificação classifica."""

    DESCONHECIDO = "desconhecido"
    ASSIMETRICO = "assimetrico"  # cone: mesmo endereço público p/ todo destino
    SIMETRICO = "simetrico"  # cada destino ganha um mapeamento novo


class Estado(enum.Enum):
    """Estados nomeados do cliente de encontro."""

    PARADO = "parado"
    REGISTRANDO_CHAVE = "registrando_chave"
    REGISTRANDO_PRESENCA = "registrando_presenca"
    ONLINE = "online"
    TESTANDO_NAT = "testando_nat"
    AGUARDANDO_FURO = "aguardando_furo"
    TENTANDO_DIRETO = "tentando_direto"
    PEDINDO_RELAY = "pedindo_relay"
    CONECTADO_DIRETO = "conectado_direto"
    CONECTADO_RELAY = "conectado_relay"
    FALHA = "falha"
    ENCERRADO = "encerrado"


class Transicao(NamedTuple):
    """Uma mudança de estado registrada no histórico do cliente."""

    de: Estado
    para: Estado
    motivo: str


class TransporteEncontro:
    """Interface mínima que um transporte de sinalização precisa cumprir.

    O transporte real (TCP enquadrado para o servidor de encontro, UDP de
    presença, WebSocket) implementa :meth:`enviar` e entrega as respostas
    chamando ``cliente.receber(mensagem)``.
    """

    def enviar(self, mensagem: dict) -> None:
        raise NotImplementedError


class TransporteFalso(TransporteEncontro):
    """Transporte de mentira para testes: só guarda o que foi enviado."""

    def __init__(self) -> None:
        self.enviadas: list[dict] = []

    def enviar(self, mensagem: dict) -> None:
        self.enviadas.append(dict(mensagem))

    def tipos_enviados(self) -> list[str]:
        return [m["tipo"] for m in self.enviadas]

    def ultima(self, tipo: str) -> Optional[dict]:
        for mensagem in reversed(self.enviadas):
            if mensagem["tipo"] == tipo:
                return mensagem
        return None


class ClienteEncontro:
    """Máquina de estados do cliente de encontro.

    Uso típico::

        cliente = ClienteEncontro(transporte, meu_id="123456789",
                                  uuid_aparelho="...", chave_publica=b"...")
        cliente.iniciar()                 # registra chave e presença
        cliente.testar_nat()              # descobre o tipo de NAT
        cliente.conectar("987654321")     # pede o furo
        # ... transporte entrega as respostas via cliente.receber(...)
        cliente.informar_resultado_direto(True)   # a corrida terminou

    ``gerar_uuid`` é injetável para os testes serem determinísticos.
    """

    #: Quantas vezes o registro de chave é refeito se o servidor disser que
    #: o UUID não confere, antes de desistir.
    MAX_TENTATIVAS_REGISTRO = 3

    def __init__(
        self,
        transporte: TransporteEncontro,
        *,
        meu_id: str,
        uuid_aparelho: str,
        chave_publica: bytes,
        gerar_uuid: Callable[[], str] = lambda: str(_uuid.uuid4()),
        ao_transitar: Optional[Callable[[Transicao], None]] = None,
        serial_configuracao: int = 0,
        modo_binario: bool = False,
    ) -> None:
        self._transporte = transporte
        self.meu_id = meu_id
        self.uuid_aparelho = uuid_aparelho
        self.chave_publica = chave_publica
        self._gerar_uuid = gerar_uuid
        self._ao_transitar = ao_transitar
        # Serial de CONFIGURACAO (§3.3): configuravel, padrao 0. Nao e
        # contador por mensagem: so muda quando um ConfigUpdate do
        # servidor, com serial maior, e adotado (uma unica vez por valor).
        self.serial_configuracao = int(serial_configuracao)
        self.modo_binario = bool(modo_binario)
        self._portas_nat_observadas: list[int] = []

        self.estado = Estado.PARADO
        self.historico: list[Transicao] = []

        self.tipo_nat = NatType.DESCONHECIDO
        self.keep_alive: Optional[int] = None
        self.config_update: Optional[dict] = None

        self.alvo: Optional[str] = None
        self.tipo_conexao = "sessao"
        self.endereco_parceiro: Optional[str] = None
        self.chave_parceiro: Optional[bytes] = None
        self.servidor_relay: Optional[str] = None
        self.uuid_sessao: Optional[str] = None
        self.motivo_falha: Optional[str] = None

        self._tentativas_registro = 0

    # ------------------------------------------------------------------
    # Infraestrutura de estados
    # ------------------------------------------------------------------

    def _mudar(self, para: Estado, motivo: str) -> None:
        transicao = Transicao(de=self.estado, para=para, motivo=motivo)
        self.estado = para
        self.historico.append(transicao)
        if self._ao_transitar is not None:
            self._ao_transitar(transicao)

    def _exigir(self, *estados: Estado, acao: str) -> None:
        if self.estado not in estados:
            nomes = ", ".join(e.value for e in estados)
            raise ErroEncontro(
                f"{acao} não aceita no estado {self.estado.value} "
                f"(esperado: {nomes})"
            )

    def _falhar(self, motivo: str) -> None:
        self.motivo_falha = motivo
        self._mudar(Estado.FALHA, motivo)

    # ------------------------------------------------------------------
    # Registro de chave e de presença (especificação, seção 3)
    # ------------------------------------------------------------------

    def iniciar(self) -> None:
        """Começa o registro: primeiro a chave pública, depois a presença."""
        self._exigir(Estado.PARADO, Estado.FALHA, acao="iniciar")
        self._tentativas_registro = 0
        self._enviar_registro_chave("início do registro")

    def _enviar(self, mensagem: dict) -> None:
        """Envia pelo transporte; no modo binario, pelo envelope §5.4."""
        if not self.modo_binario:
            self._transporte.enviar(mensagem)
            return
        nome, valores = _interno_para_envelope(mensagem)
        bruto = _codificacao.codificar_envelope(nome, valores)
        # Transportes que expoem enviar_bytes recebem os bytes crus;
        # os demais recebem os bytes como a "mensagem".
        enviar_bytes = getattr(self._transporte, "enviar_bytes", None)
        if callable(enviar_bytes):
            enviar_bytes(bruto)
        else:
            self._transporte.enviar(bruto)

    def _repassar_keep_alive(self) -> None:
        """keep_alive do RegisterPkResponse -> ajuste do transporte."""
        if self.keep_alive is None:
            return
        ajustar = getattr(self._transporte, "ajustar_keep_alive", None)
        if callable(ajustar):
            ajustar(self.keep_alive)
        elif hasattr(self._transporte, "keep_alive_s"):
            self._transporte.keep_alive_s = float(self.keep_alive)

    def _aplicar_config_update(self, bruto) -> bool:
        """Adota um ConfigUpdate uma unica vez (serial maior vence)."""
        if bruto is None:
            return False
        if isinstance(bruto, dict):
            config = {
                "serial": bruto.get("serial"),
                "servidores": list(bruto.get(
                    "servidores", bruto.get("rendezvous_servers", []))),
            }
        else:
            return False
        serial = config.get("serial")
        if serial is None or int(serial) <= self.serial_configuracao:
            return False
        self.serial_configuracao = int(serial)
        self.config_update = config
        return True

    def _enviar_registro_chave(self, motivo: str) -> None:
        self._mudar(Estado.REGISTRANDO_CHAVE, motivo)
        self._enviar(
            {
                "tipo": "RegisterPk",
                "id": self.meu_id,
                "uuid": self.uuid_aparelho,
                "pk": self.chave_publica,
            }
        )

    def _enviar_registro_presenca(self, motivo: str) -> None:
        self._mudar(Estado.REGISTRANDO_PRESENCA, motivo)
        self._enviar(
            {
                "tipo": "RegisterPeer",
                "id": self.meu_id,
                "serial": self.serial_configuracao,
            }
        )

    def _ao_register_pk_response(self, mensagem: dict) -> None:
        resultado = mensagem.get("resultado")
        if mensagem.get("keep_alive") is not None:
            self.keep_alive = int(mensagem["keep_alive"])
            self._repassar_keep_alive()
        if resultado == "ok":
            self._enviar_registro_presenca("chave registrada")
            return
        if resultado == "uuid_nao_confere":
            # O servidor não reconhece este UUID para o ID: gera-se uma
            # nova identidade de registro e tenta de novo, com limite.
            self._tentativas_registro += 1
            if self._tentativas_registro > self.MAX_TENTATIVAS_REGISTRO:
                self._falhar("uuid não confere após várias tentativas")
                return
            self.uuid_aparelho = self._gerar_uuid()
            self._enviar_registro_chave("uuid não conferiu; novo uuid")
            return
        motivos = {
            "id_existe": "ID já existe no servidor",
            "muito_frequente": "tentativas demais de registro",
            "id_invalido": "formato de ID inválido",
            "nao_suportado": "registro não suportado pelo servidor",
            "erro_servidor": "erro do servidor de encontro",
        }
        self._falhar(motivos.get(resultado, f"registro recusado: {resultado}"))

    def _ao_register_peer_response(self, mensagem: dict) -> None:
        self._aplicar_config_update(
            mensagem.get("config_update", mensagem.get("configure_update")))
        if mensagem.get("request_pk"):
            # O servidor pediu a chave de novo: refaz o registro de chave.
            self._enviar_registro_chave("servidor pediu a chave (request_pk)")
            return
        self._mudar(Estado.ONLINE, "presença registrada")

    def sinalizacao_caiu(self) -> None:
        """A conexão de sinalização caiu: refaz o registro, como o mediador.

        Sessão já aberta não é derrubada (a especificação é explícita:
        queda da sinalização não derruba sessão em curso).
        """
        if self.estado in (Estado.CONECTADO_DIRETO, Estado.CONECTADO_RELAY):
            return
        if self.estado in (Estado.PARADO, Estado.ENCERRADO):
            return
        self._tentativas_registro = 0
        self._enviar_registro_chave("sinalização caiu; registrando de novo")

    # ------------------------------------------------------------------
    # Teste de NAT (especificação, seção 3.4)
    # ------------------------------------------------------------------

    def testar_nat(self) -> None:
        """Pede ao servidor a medição do tipo de NAT deste aparelho."""
        self._exigir(Estado.ONLINE, acao="testar_nat")
        self._mudar(Estado.TESTANDO_NAT, "pedido de teste de NAT")
        self._enviar({"tipo": "TestNatRequest", "id": self.meu_id})

    @staticmethod
    def classificar_nat(portas_observadas: list[int]) -> NatType:
        """Classifica o NAT comparando os mapeamentos observados.

        Se toda conexão de teste saiu pelo mesmo endereço público, o NAT é
        de cone (assimétrico no vocabulário da especificação); se cada
        destino ganhou uma porta pública diferente, é simétrico. Com menos
        de duas observações não dá pra concluir nada.
        """
        if len(portas_observadas) < 2:
            return NatType.DESCONHECIDO
        if len(set(portas_observadas)) == 1:
            return NatType.ASSIMETRICO
        return NatType.SIMETRICO

    def _ao_test_nat_response(self, mensagem: dict) -> None:
        # Contrato real (§3.4/§5.4): cada resposta traz UMA porta
        # observada ("porta"/"port"); a classificacao junta as
        # observacoes de duas respostas/conexoes.
        porta = mensagem.get("porta", mensagem.get("port"))
        if porta is not None:
            self._portas_nat_observadas.append(int(porta))
        elif mensagem.get("portas_observadas"):
            self._portas_nat_observadas.extend(
                int(p) for p in mensagem["portas_observadas"])
        self.tipo_nat = self.classificar_nat(self._portas_nat_observadas)
        self._aplicar_config_update(
            mensagem.get("config_update", mensagem.get("configure_update")))
        self._mudar(
            Estado.ONLINE, f"teste de NAT concluído: {self.tipo_nat.value}"
        )

    # ------------------------------------------------------------------
    # Abertura de conexão (especificação, seção 4)
    # ------------------------------------------------------------------

    def conectar(
        self,
        alvo: str,
        *,
        tipo_conexao: str = "sessao",
        forcar_relay: bool = False,
    ) -> None:
        """Pede conexão com o ID ``alvo``.

        Sem ``forcar_relay``, manda o pedido de furo e espera o parceiro
        ser apresentado. Com ``forcar_relay``, pula direto para o relay.
        """
        self._exigir(Estado.ONLINE, acao="conectar")
        self.alvo = alvo
        self.tipo_conexao = tipo_conexao
        self.motivo_falha = None
        if forcar_relay:
            self._pedir_relay("relay forçado pelo usuário")
            return
        self._mudar(Estado.AGUARDANDO_FURO, f"pedido de furo para {alvo}")
        self._enviar(
            {
                "tipo": "PunchHoleRequest",
                "id": alvo,
                "nat_type": self.tipo_nat.value,
                "conn_type": tipo_conexao,
            }
        )

    def _ao_punch_hole_response(self, mensagem: dict) -> None:
        falha = mensagem.get("falha")
        if falha:
            motivos = {
                "id_inexistente": "ID inexistente",
                "offline": "parceiro offline",
                "licenca": "problema de licença",
            }
            self._falhar(motivos.get(falha, f"furo recusado: {falha}"))
            return
        if mensagem.get("relay_sugerido"):
            self.servidor_relay = mensagem["relay_sugerido"]
        if mensagem.get("id_pk") is not None:
            self.chave_parceiro = mensagem["id_pk"]
        if mensagem.get("mesma_rede") and mensagem.get("endereco_local"):
            # Atalho da mesma rede local: o endereço interno veio na
            # resposta (caminho FetchLocalAddr/LocalAddr da especificação).
            self.endereco_parceiro = mensagem["endereco_local"]
            self._mudar(Estado.TENTANDO_DIRETO, "mesma rede local")
            return
        self.endereco_parceiro = mensagem.get("endereco_publico")
        self._mudar(Estado.TENTANDO_DIRETO, "furo aberto; tentando direto")

    def informar_resultado_direto(self, sucesso: bool) -> None:
        """Entrega o resultado da corrida de transportes diretos.

        Quem roda a corrida (TCP, UDP, IPv6, WebRTC) chama isto com o
        desfecho. Sucesso fecha a conexão direta; fracasso cai para o
        relay, como manda a especificação.
        """
        self._exigir(Estado.TENTANDO_DIRETO, acao="informar_resultado_direto")
        if sucesso:
            self._mudar(Estado.CONECTADO_DIRETO, "conexão direta estabelecida")
        else:
            self._pedir_relay("nenhum transporte direto fechou a tempo")

    # ------------------------------------------------------------------
    # Relay (especificação, seção 4.4)
    # ------------------------------------------------------------------

    def _pedir_relay(self, motivo: str) -> None:
        self.uuid_sessao = self._gerar_uuid()
        self._mudar(Estado.PEDINDO_RELAY, motivo)
        self._enviar(
            {
                "tipo": "RequestRelay",
                "id": self.alvo,
                "uuid": self.uuid_sessao,
                "relay": self.servidor_relay,
                "conn_type": self.tipo_conexao,
            }
        )

    def _ao_relay_response(self, mensagem: dict) -> None:
        recusa = mensagem.get("recusa")
        if recusa:
            self._falhar(f"relay recusado: {recusa}")
            return
        if mensagem.get("id_pk") is not None:
            self.chave_parceiro = mensagem["id_pk"]
        self._mudar(Estado.CONECTADO_RELAY, "relay emparelhado")

    # ------------------------------------------------------------------
    # Entrada de mensagens e encerramento
    # ------------------------------------------------------------------

    def receber(self, mensagem) -> None:
        """Entrega uma mensagem vinda do servidor de encontro.

        No modo binario, ``mensagem`` pode ser bytes do envelope
        (vd_codificacao) e e traduzida pros dicts internos aqui.
        """
        if isinstance(mensagem, (bytes, bytearray)):
            if not self.modo_binario:
                raise ErroEncontro("bytes recebidos fora do modo binario")
            nome, valores = _codificacao.decodificar_envelope(bytes(mensagem))
            if nome in ("KeyExchange", "KxParams"):
                # §6.3 item 5: mensagem da troca de chaves intercalada
                # é consumida pelo laço da troca, nunca vira a resposta
                # esperada nem erro.
                return
            mensagem = _envelope_para_interno(nome, valores)
        tipo = mensagem.get("tipo")
        if tipo in ("KeyExchange", "KxParams"):
            # §6.3 item 5, idem para a entrada já traduzida em dict.
            return
        if tipo == "ConfigUpdate":
            # ConfigUpdate solto: atualiza o serial uma unica vez,
            # em qualquer estado, sem transicao.
            self._aplicar_config_update(mensagem)
            return
        if self.estado is Estado.REGISTRANDO_CHAVE and tipo == "RegisterPkResponse":
            self._ao_register_pk_response(mensagem)
        elif (
            self.estado is Estado.REGISTRANDO_PRESENCA
            and tipo == "RegisterPeerResponse"
        ):
            self._ao_register_peer_response(mensagem)
        elif self.estado is Estado.TESTANDO_NAT and tipo == "TestNatResponse":
            self._ao_test_nat_response(mensagem)
        elif self.estado is Estado.AGUARDANDO_FURO and tipo == "PunchHoleResponse":
            self._ao_punch_hole_response(mensagem)
        elif self.estado is Estado.PEDINDO_RELAY and tipo == "RelayResponse":
            self._ao_relay_response(mensagem)
        else:
            raise ErroEncontro(
                f"mensagem {tipo!r} inesperada no estado {self.estado.value}"
            )

    def encerrar(self) -> None:
        """Encerra o cliente de encontro (não manda nada pela rede)."""
        if self.estado is not Estado.ENCERRADO:
            self._mudar(Estado.ENCERRADO, "encerrado pelo usuário")


# ----------------------------------------------------------------------
# Adaptador binario (§5.4): dict interno <-> dict do envelope
# ----------------------------------------------------------------------

_NAT_PARA_INT = {"desconhecido": 0, "assimetrico": 1, "simetrico": 2}
_NAT_DE_INT = {v: k for k, v in _NAT_PARA_INT.items()}
_CONN_PARA_INT = {"sessao": 0, "arquivo": 1, "tunel": 2, "rdp": 3,
                  "camera": 4, "terminal": 5}
_RESULT_DE_INT = {0: "ok", 1: "uuid_nao_confere", 2: "id_existe",
                  3: "muito_frequente", 4: "id_invalido",
                  5: "nao_suportado", 6: "erro_servidor",
                  7: "nao_implantado"}
_FALHA_DE_INT = {0: None, 1: "id_inexistente", 2: "offline", 3: "licenca"}


def _endereco_texto(socket_addr) -> Optional[str]:
    if not socket_addr:
        return None
    host, porta = _addrmangle.decodificar(bytes(socket_addr))
    return f"{host}:{porta}"


def _interno_para_envelope(mensagem: dict):
    """Traduz o dict interno pro (nome, valores) do envelope §5.4."""
    tipo = mensagem["tipo"]
    if tipo == "RegisterPk":
        return tipo, {"id": mensagem["id"], "uuid": mensagem["uuid"],
                      "pk": mensagem["pk"]}
    if tipo == "RegisterPeer":
        return tipo, {"id": mensagem["id"],
                      "serial": int(mensagem.get("serial", 0))}
    if tipo == "TestNatRequest":
        return tipo, {}
    if tipo == "PunchHoleRequest":
        valores = {"id": mensagem["id"],
                   "nat_type": _NAT_PARA_INT.get(
                       mensagem.get("nat_type", "desconhecido"), 0),
                   "conn_type": _CONN_PARA_INT.get(
                       mensagem.get("conn_type", "sessao"), 0)}
        for chave in ("token", "licence_key", "switch_code", "version"):
            if mensagem.get(chave):
                valores[chave] = mensagem[chave]
        return tipo, valores
    if tipo == "RequestRelay":
        valores = {"id": mensagem["id"], "uuid": mensagem["uuid"],
                   "relay_server": mensagem.get("relay") or "",
                   "conn_type": _CONN_PARA_INT.get(
                       mensagem.get("conn_type", "sessao"), 0)}
        if mensagem.get("secure"):
            valores["secure"] = True
        if mensagem.get("licence_key"):
            valores["licence_key"] = mensagem["licence_key"]
        if mensagem.get("endereco"):
            valores["socket_addr"] = _addrmangle.codificar(
                mensagem["endereco"])
        return tipo, valores
    raise ErroEncontro(f"sem traducao binaria para {tipo!r}")


def _envelope_para_interno(nome: str, valores: dict) -> dict:
    """Traduz (nome, valores) do envelope §5.4 pro dict interno."""
    if nome == "RegisterPkResponse":
        return {"tipo": nome,
                "resultado": _RESULT_DE_INT.get(
                    valores.get("result", 0), "erro_servidor"),
                "keep_alive": valores.get("keep_alive") or None}
    if nome == "RegisterPeerResponse":
        saida = {"tipo": nome,
                 "request_pk": bool(valores.get("request_pk"))}
        if valores.get("configure_update") is not None:
            saida["config_update"] = valores["configure_update"]
        return saida
    if nome == "TestNatResponse":
        saida = {"tipo": nome, "porta": valores.get("port")}
        if valores.get("configure_update") is not None:
            saida["config_update"] = valores["configure_update"]
        return saida
    if nome == "ConfigUpdate":
        return {"tipo": nome, "serial": valores.get("serial", 0),
                "servidores": list(valores.get("rendezvous_servers", []))}
    if nome == "PunchHoleResponse":
        return {"tipo": nome,
                "falha": _FALHA_DE_INT.get(valores.get("failure", 0)),
                "endereco_publico": _endereco_texto(
                    valores.get("socket_addr")),
                "id_pk": valores.get("pk") or None,
                "relay_sugerido": valores.get("relay_server") or None,
                "mesma_rede": bool(valores.get("same_network")),
                "nat_type": _NAT_DE_INT.get(valores.get("nat_type", 0))}
    if nome == "RelayResponse":
        return {"tipo": nome,
                "recusa": valores.get("refuse_reason") or None,
                "id_pk": valores.get("pk") or None,
                "uuid": valores.get("uuid") or None,
                "id": valores.get("id") or None,
                "endereco_publico": _endereco_texto(
                    valores.get("socket_addr"))}
    raise ErroEncontro(f"sem traducao binaria para {nome!r}")

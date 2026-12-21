"""Cliente de encontro (rendezvous) do Virtux Desk.

Recriação própria (método REA) a partir do comportamento descrito na
ESPEC-RECRIACAO-02: registro de chave e de presença, teste de tipo de NAT,
pedido de furo (punch hole) para conexão direta, atalho para a mesma rede
local e pedido de relay como reserva quando o direto não fecha. Se a
sinalização cair no meio de uma tentativa, o registro é refeito e a
tentativa é retomada sozinha (ESPEC-02 §4.5); sessão já aberta não é
derrubada pela queda.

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
import itertools
import uuid as _uuid
from typing import Callable, NamedTuple, Optional

try:
    from vd_encontro_config import ValidadorConfigUpdate
except ImportError:  # módulo vizinho indisponível: guarda o campo cru
    ValidadorConfigUpdate = None

try:
    from vd_encontro_software_update import ValidadorSoftwareUpdate
except ImportError:  # módulo vizinho indisponível: anúncio é recusado
    ValidadorSoftwareUpdate = None

try:
    from vd_encontro_ice import ColetorIceCandidate
except ImportError:  # módulo vizinho indisponível: candidato é recusado
    ColetorIceCandidate = None

try:
    from vd_encontro_endereco_local import RespostaEnderecoLocal
except ImportError:  # módulo vizinho indisponível: pedido é recusado
    RespostaEnderecoLocal = None

try:
    from vd_encontro_proxy_http import ProxyHttpCliente
except ImportError:  # módulo vizinho indisponível: pedido é recusado
    ProxyHttpCliente = None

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
        versao_programa: Optional[str] = None,
        fonte_endereco_local=None,
    ) -> None:
        self._transporte = transporte
        self.meu_id = meu_id
        self.uuid_aparelho = uuid_aparelho
        self.chave_publica = chave_publica
        self._gerar_uuid = gerar_uuid
        self._ao_transitar = ao_transitar

        self.estado = Estado.PARADO
        self.historico: list[Transicao] = []

        self.tipo_nat = NatType.DESCONHECIDO
        self.keep_alive: Optional[int] = None
        self.config_update: Optional[dict] = None
        # ConfigUpdate (§3.4) só entra validada: serial crescente e
        # lista de endpoints conferida por vd_encontro_config; sem o
        # módulo vizinho, o campo é guardado cru, como antes.
        self._validador_config = (
            ValidadorConfigUpdate() if ValidadorConfigUpdate is not None
            else None
        )
        self.motivo_config_recusada: Optional[str] = None
        # SoftwareUpdate (§5.1): anúncio de nova versão só entra
        # validado (versão maior que a do programa, endereço https)
        # por vd_encontro_software_update; sem versão do programa ou
        # sem o módulo vizinho, todo anúncio é recusado, nunca cru.
        self._validador_software = (
            ValidadorSoftwareUpdate(versao_programa)
            if versao_programa is not None
            and ValidadorSoftwareUpdate is not None
            else None
        )
        self.software_update: Optional[dict] = None
        self.motivo_software_recusado: Optional[str] = None
        # IceCandidate (§4.4/§5.1): candidato ICE só entra validado
        # (forma, dedup, teto e fim) por vd_encontro_ice; sem o
        # módulo vizinho, todo candidato é recusado, nunca cru.
        self._coletor_ice = (
            ColetorIceCandidate() if ColetorIceCandidate is not None
            else None
        )
        self.motivo_ice_recusado: Optional[str] = None
        # Endereço local (§4.2 passo 6): como controlado, o aviso
        # pedir_endereco_local só é respondido com endereço mesmo
        # local conferido por vd_encontro_endereco_local; sem o
        # módulo vizinho ou sem a fonte do endereço, nada é respondido.
        self._resposta_endereco_local = (
            RespostaEnderecoLocal(fonte_endereco_local)
            if RespostaEnderecoLocal is not None
            else None
        )
        self.motivo_endereco_local: Optional[str] = None
        # Proxy HTTP (§5.1): pedido HttpProxyRequest sai validado e a
        # resposta HttpProxyResponse só entra casada com um pedido
        # pendente, pela regra de vd_encontro_proxy_http; sem o módulo
        # vizinho, pedir levanta erro e a resposta é recusada.
        self._proxy_http = (
            ProxyHttpCliente() if ProxyHttpCliente is not None else None
        )
        self.resposta_http_proxy: Optional[dict] = None
        self.motivo_http_proxy: Optional[str] = None

        self.alvo: Optional[str] = None
        self.tipo_conexao = "sessao"
        self.endereco_parceiro: Optional[str] = None
        self.chave_parceiro: Optional[bytes] = None
        self.servidor_relay: Optional[str] = None
        self.uuid_sessao: Optional[str] = None
        self.motivo_falha: Optional[str] = None

        self._serial = itertools.count(1)
        self._tentativas_registro = 0
        # Tentativa interrompida pela queda da sinalização, pra retomar
        # sozinha quando o registro refeito terminar: "furo", "relay"
        # ou "nat" (ESPEC-02 §4.5). None quando não há nada pendente.
        self._retomar: Optional[str] = None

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
        self._retomar = None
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

    def _enviar_registro_chave(self, motivo: str) -> None:
        self._mudar(Estado.REGISTRANDO_CHAVE, motivo)
        self._transporte.enviar(
            {
                "tipo": "RegisterPk",
                "id": self.meu_id,
                "uuid": self.uuid_aparelho,
                "pk": self.chave_publica,
            }
        )

    def _enviar_registro_presenca(self, motivo: str) -> None:
        self._mudar(Estado.REGISTRANDO_PRESENCA, motivo)
        self._transporte.enviar(
            {
                "tipo": "RegisterPeer",
                "id": self.meu_id,
                "serial": next(self._serial),
            }
        )

    def _ao_register_pk_response(self, mensagem: dict) -> None:
        resultado = mensagem.get("resultado")
        if mensagem.get("keep_alive") is not None:
            self.keep_alive = int(mensagem["keep_alive"])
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
        if mensagem.get("request_pk"):
            # O servidor pediu a chave de novo: refaz o registro de chave.
            self._enviar_registro_chave("servidor pediu a chave (request_pk)")
            return
        self._mudar(Estado.ONLINE, "presença registrada")
        if self._retomar is not None:
            # A queda da sinalização interrompeu uma tentativa: retoma
            # por conta própria, sem quem chamou precisar repetir nada
            # (ESPEC-02 §4.5).
            retomar, self._retomar = self._retomar, None
            if retomar == "nat":
                self.testar_nat()
            elif retomar == "relay":
                self._pedir_relay(
                    "sinalização reconectada; retomando o pedido de relay"
                )
            else:
                self._enviar_pedido_furo(
                    "sinalização reconectada; retomando o pedido de furo"
                )

    def sinalizacao_caiu(self) -> None:
        """A conexão de sinalização caiu: refaz o registro, como o mediador.

        Sessão já aberta não é derrubada (a especificação é explícita:
        queda da sinalização não derruba sessão em curso). Tentativa em
        andamento (furo, corrida direta, pedido de relay ou teste de
        NAT) não se perde: fica marcada e é retomada sozinha quando o
        registro refeito termina, em ``_ao_register_peer_response``.
        """
        if self.estado in (Estado.CONECTADO_DIRETO, Estado.CONECTADO_RELAY):
            return
        if self.estado in (Estado.PARADO, Estado.ENCERRADO):
            return
        if self.estado in (Estado.AGUARDANDO_FURO, Estado.TENTANDO_DIRETO):
            self._retomar = "furo"
        elif self.estado is Estado.PEDINDO_RELAY:
            self._retomar = "relay"
        elif self.estado is Estado.TESTANDO_NAT:
            self._retomar = "nat"
        else:
            self._retomar = None
        self._tentativas_registro = 0
        self._enviar_registro_chave("sinalização caiu; registrando de novo")

    # ------------------------------------------------------------------
    # Teste de NAT (especificação, seção 3.4)
    # ------------------------------------------------------------------

    def testar_nat(self) -> None:
        """Pede ao servidor a medição do tipo de NAT deste aparelho."""
        self._exigir(Estado.ONLINE, acao="testar_nat")
        self._mudar(Estado.TESTANDO_NAT, "pedido de teste de NAT")
        self._transporte.enviar({"tipo": "TestNatRequest", "id": self.meu_id})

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
        portas = list(mensagem.get("portas_observadas") or [])
        self.tipo_nat = self.classificar_nat(portas)
        if mensagem.get("config_update") is not None:
            if self._validador_config is not None:
                ok, motivo, config = self._validador_config.aplicar(
                    mensagem["config_update"]
                )
                if ok:
                    self.config_update = config
                    self.motivo_config_recusada = None
                else:
                    # Velha ou inválida: a lista vigente NÃO muda e o
                    # motivo fica registrado pra diagnóstico.
                    self.motivo_config_recusada = motivo
            else:
                self.config_update = mensagem["config_update"]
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
        self._retomar = None
        if forcar_relay:
            self._pedir_relay("relay forçado pelo usuário")
            return
        self._enviar_pedido_furo(f"pedido de furo para {alvo}")

    def _enviar_pedido_furo(self, motivo: str) -> None:
        """Manda o PunchHoleRequest do alvo atual e espera a resposta."""
        self._mudar(Estado.AGUARDANDO_FURO, motivo)
        self._transporte.enviar(
            {
                "tipo": "PunchHoleRequest",
                "id": self.alvo,
                "nat_type": self.tipo_nat.value,
                "conn_type": self.tipo_conexao,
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
        self._transporte.enviar(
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

    def _ao_software_update(self, mensagem: dict) -> None:
        # Anúncio de nova versão vale em qualquer estado (é aviso do
        # servidor, não resposta de um pedido) e não muda o estado.
        if self._validador_software is None:
            self.motivo_software_recusado = "validacao_indisponivel"
            return
        ok, motivo, anuncio = self._validador_software.aplicar(mensagem)
        if ok:
            self.software_update = anuncio
            self.motivo_software_recusado = None
        else:
            self.motivo_software_recusado = motivo

    def _ao_ice_candidate(self, mensagem: dict) -> None:
        if self._coletor_ice is None:
            self.motivo_ice_recusado = "coletor_indisponivel"
            return
        ok, motivo, _registro = self._coletor_ice.aplicar(mensagem)
        self.motivo_ice_recusado = None if ok else motivo

    def _ao_pedir_endereco_local(self, mensagem: dict) -> None:
        # Aviso do servidor vale em qualquer estado (este aparelho é
        # o controlado do atalho) e não muda o estado: validado o
        # pedido, a resposta endereco_local sai pelo transporte.
        if self._resposta_endereco_local is None:
            self.motivo_endereco_local = "resposta_indisponivel"
            return
        ok, motivo, resposta = self._resposta_endereco_local.responder(
            mensagem, self.meu_id)
        if ok:
            self.motivo_endereco_local = None
            self._transporte.enviar(resposta)
        else:
            self.motivo_endereco_local = motivo

    def endereco_local_resumo(self) -> dict:
        """Contadores do atalho de mesma rede, sem endereço."""
        if self._resposta_endereco_local is None:
            return {"pedidos": 0, "pendentes": 0, "respondidos": 0,
                    "recusados": 0, "substituidos": 0}
        return self._resposta_endereco_local.resumo()

    def pedir_http_proxy(self, metodo: str, caminho: str, *,
                         cabecalhos=None, corpo=None) -> dict:
        """Pede um serviço HTTP pela sinalização (HttpProxyRequest).

        O pedido sai validado por vd_encontro_proxy_http (método da
        lista, caminho relativo, sem cabeçalho de segredo) e fica
        pendente até a HttpProxyResponse voltar com o mesmo
        identificador. Pedido inválido levanta ErroEncontro e nada é
        enviado. Vale em qualquer estado: é serviço da sinalização,
        não passo da abertura de conexão.
        """
        if self._proxy_http is None:
            raise ErroEncontro("proxy HTTP indisponível")
        ok, motivo, mensagem = self._proxy_http.montar_pedido(
            metodo, caminho, cabecalhos, corpo)
        if not ok:
            self.motivo_http_proxy = motivo
            raise ErroEncontro(f"pedido HTTP recusado: {motivo}")
        self.motivo_http_proxy = None
        self._transporte.enviar(mensagem)
        return mensagem

    def _ao_http_proxy_response(self, mensagem: dict) -> None:
        # Resposta do proxy HTTP vale em qualquer estado e não muda o
        # estado: só entra casada com um pedido pendente deste cliente.
        if self._proxy_http is None:
            self.motivo_http_proxy = "proxy_indisponivel"
            return
        ok, motivo, resposta = self._proxy_http.aplicar(mensagem)
        if ok:
            self.resposta_http_proxy = resposta
            self.motivo_http_proxy = None
        else:
            self.motivo_http_proxy = motivo

    def proxy_http_resumo(self) -> dict:
        """Contadores do proxy HTTP, sem caminho, cabeçalho ou corpo."""
        if self._proxy_http is None:
            return {"montados": 0, "pendentes": 0, "respondidos": 0,
                    "recusados": 0}
        return self._proxy_http.resumo()

    @property
    def candidatos_ice(self) -> list:
        """Candidatos ICE aceitos, na preferência host>srflx>prflx>relay."""
        if self._coletor_ice is None:
            return []
        return self._coletor_ice.candidatos()

    def enviar_candidato_ice(self, candidato=None, *, para=None,
                             sdp_mid=None, sdp_mline_index=None,
                             fim=False) -> None:
        """Manda um candidato ICE (ou o fim deles) pela sinalização.

        O destino é `para` ou o alvo da conexão em curso. Candidato
        local é conferido pela mesma regra do coletor antes de sair:
        linha inválida levanta ErroEncontro e nada é enviado.
        """
        destino = para or self.alvo
        if not destino:
            raise ErroEncontro("candidato ICE sem destino")
        mensagem: dict = {"tipo": "IceCandidate", "de": self.meu_id,
                          "para": destino}
        if fim:
            mensagem["fim"] = True
        else:
            if not isinstance(candidato, str) or \
                    not candidato.startswith("candidate:"):
                raise ErroEncontro("candidato ICE invalido")
            mensagem["candidato"] = candidato
        if sdp_mid is not None:
            mensagem["sdp_mid"] = sdp_mid
        if sdp_mline_index is not None:
            mensagem["sdp_mline_index"] = sdp_mline_index
        self._transporte.enviar(mensagem)

    def receber(self, mensagem: dict) -> None:
        """Entrega uma mensagem vinda do servidor de encontro."""
        tipo = mensagem.get("tipo")
        if tipo == "SoftwareUpdate":
            self._ao_software_update(mensagem)
            return
        if tipo == "IceCandidate":
            self._ao_ice_candidate(mensagem)
            return
        if tipo == "pedir_endereco_local":
            self._ao_pedir_endereco_local(mensagem)
            return
        if tipo == "HttpProxyResponse":
            self._ao_http_proxy_response(mensagem)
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
        self._retomar = None
        if self.estado is not Estado.ENCERRADO:
            self._mudar(Estado.ENCERRADO, "encerrado pelo usuário")

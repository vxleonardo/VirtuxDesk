# -*- coding: utf-8 -*-
"""Integração da prova de posse nas voltas do relé do Virtux Desk.

Código novo e original, escrito a partir da ESPEC-RECRIACAO-02 §4.4 e
da pendência registrada no README do servidor: a guarda de prova de
posse (`vd_servidor_rele_prova.GuardaRele`) fechou o sequestro do
anexo, mas nada a usava — a volta TCP (`ServidorReleTcp`) e a volta
UDP (`ServidorReleUdp`) seguiam chamando `ServidorRele.anexar`
direto, só com {"sessao", "aparelho"}, e a ligação de pareamento
(`vd_servidor_rele_encontro`) registrava a sessão no núcleo sem
emitir prova nenhuma. Quem soubesse o código da sessão ainda podia
anexar por essas voltas e derrubar o lado legítimo.

Este módulo é o integrador que liga a guarda de verdade, sem mudar
o núcleo, a guarda nem as voltas originais:

- `PareamentoComProvas(encontro, guarda)`: apresenta o código ao
  servidor de encontro e, só no pareamento de verdade, registra a
  sessão pela guarda (que registra no núcleo e emite uma prova por
  lado). `mensagem_para(resposta, aparelho)` separa a entrega: a
  mensagem de cada lado leva SÓ a prova daquele lado — a prova do
  outro nunca viaja pra quem não deve recebê-la, e a camada de
  sinalização cifrada é quem entrega cada uma.
- `ServidorReleTcpGuardado(guarda)`: volta TCP em que a linha de
  apresentação passa a ser {"sessao", "aparelho", "prova"}; sem a
  prova certa daquele lado a conexão cai ANTES de tocar no núcleo
  (o transporte legítimo nunca é substituído nem fechado) e, com
  ela, o anexo e o repasse seguem pelo núcleo cego de sempre.
- `ServidorReleUdpGuardado(guarda, transporte=...)`: volta UDP em
  que a mensagem `apresentar` exige o campo `prova`; a amarração de
  origem e o repasse seguem as mesmas regras da volta UDP original,
  mas o anexo passa pela guarda.
- Nas duas voltas, o fim da sessão (queda/saída de um lado) também
  apaga as provas da guarda (`esquecer`), pra prova de sessão morta
  não valer numa sessão futura de mesmo código.
- Campo com cara de segredo em qualquer mensagem é recusado antes
  de consumir código ou tocar na guarda; `resumo()` só traz
  contadores — prova nenhuma sai daqui, nem em claro nem inteira.

Prova com rede de verdade (dois aparelhos, NAT real) fica pra
máquina do prestador. Biblioteca padrão apenas.
"""

from __future__ import annotations

import json
import socket
import threading

try:  # imports como módulo vizinho (uso real, dentro da pasta)
    from vd_servidor_rele import (
        ErroRele, ServidorRele, TransporteSoquete, TETO_PACOTE_PADRAO)
    from vd_servidor_rele_prova import ErroReleProva, GuardaRele
    from vd_servidor_rele_udp import ServidorReleUdp, TransporteUdpRele
except ImportError:  # pragma: no cover - caminho de teste local
    ErroRele = Exception  # type: ignore
    ServidorRele = None  # type: ignore
    TransporteSoquete = None  # type: ignore
    TETO_PACOTE_PADRAO = 4 * 1024 * 1024  # type: ignore
    ErroReleProva = Exception  # type: ignore
    GuardaRele = None  # type: ignore
    ServidorReleUdp = object  # type: ignore
    TransporteUdpRele = None  # type: ignore

__all__ = [
    "ErroIntegracaoRele",
    "PareamentoComProvas",
    "ServidorReleTcpGuardado",
    "ServidorReleUdpGuardado",
]

_TRECHOS_SEGREDO = ("senha", "segredo", "token", "api_key", "apikey",
                    "chave_privada", "chaveprivada", "credencial",
                    "password", "secret")


class ErroIntegracaoRele(Exception):
    """Recusa do integrador, com o motivo em linguagem simples."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


def _tem_segredo(valor) -> bool:
    if isinstance(valor, dict):
        for nome, item in valor.items():
            if any(t in str(nome).strip().lower() for t in _TRECHOS_SEGREDO):
                return True
            if _tem_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_segredo(item) for item in valor)
    return False


class PareamentoComProvas:
    """Pareamento do encontro registrando pela guarda e separando provas.

    `encontro` é um ServidorEncontro (ou dublê com `relay_entrar`
    assíncrono); `guarda` é uma `GuardaRele` sobre o mesmo núcleo que
    as voltas usam.
    """

    def __init__(self, encontro, guarda, endereco_rele=None):
        if encontro is None:
            raise ErroIntegracaoRele("encontro_ausente")
        if guarda is None:
            raise ErroIntegracaoRele("guarda_ausente")
        self._encontro = encontro
        self._guarda = guarda
        self._endereco_rele = (endereco_rele or "").strip()
        self.ultimo_erro = None
        self.total_pareamentos = 0
        self.recusas = 0

    async def entrar(self, aparelho, mensagem) -> dict:
        """Apresenta o código; pareou, registra pela guarda com provas.

        A resposta carrega `provas_por_lado` SÓ pra camada local
        separar a entrega com `mensagem_para` — ela nunca deve ser
        enviada inteira a nenhum dos lados.
        """
        if not isinstance(mensagem, dict):
            return {"tipo": "relay_resposta",
                    "resultado": "mensagem_invalida"}
        if _tem_segredo(mensagem):
            self.recusas += 1
            return {"tipo": "relay_resposta",
                    "resultado": "segredo_recusado"}
        resposta = await self._encontro.relay_entrar(aparelho, mensagem)
        if not isinstance(resposta, dict) \
                or resposta.get("tipo") != "relay_pareado":
            return resposta
        sessao = str(resposta.get("sessao") or "")
        criador = str(resposta.get("par") or "")
        segundo = str(getattr(aparelho, "id", "") or "")
        saida = dict(resposta)
        try:
            provas = self._guarda.registrar(sessao, criador, segundo)
        except Exception as exc:
            motivo = getattr(exc, "motivo", None) or str(exc) \
                or "registro_falhou"
            self.ultimo_erro = str(motivo)
            saida["rele_registrado"] = False
            saida["erro_rele"] = str(motivo)
            return saida
        self.ultimo_erro = None
        self.total_pareamentos += 1
        saida["rele_registrado"] = True
        saida["provas_por_lado"] = {
            criador: provas["lado_a"],
            segundo: provas["lado_b"],
        }
        if self._endereco_rele:
            saida["endereco_rele"] = self._endereco_rele
        return saida

    @staticmethod
    def mensagem_para(resposta: dict, aparelho: str) -> dict:
        """Cópia da resposta pra UM lado: só a prova dele, nada da do outro."""
        saida = {k: v for k, v in dict(resposta).items()
                 if k != "provas_por_lado"}
        provas = dict(resposta).get("provas_por_lado") or {}
        if aparelho in provas:
            saida["prova_rele"] = provas[aparelho]
        return saida

    def resumo(self) -> dict:
        return {"pareamentos": self.total_pareamentos,
                "recusas": self.recusas,
                "guarda": self._guarda.resumo()}


class ServidorReleTcpGuardado:
    """Volta TCP do relé com apresentação por prova de posse.

    Linha de apresentação: {"sessao": ..., "aparelho": ...,
    "prova": ...}\\n — depois, pacotes com a moldura de
    `TransporteSoquete`, como na volta original.
    """

    def __init__(self, guarda, host: str = "127.0.0.1", porta: int = 0):
        if guarda is None:
            raise ErroIntegracaoRele("guarda_ausente")
        self._guarda = guarda
        self._rele = guarda._rele
        self.host = host
        self._servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._servidor.bind((host, porta))
        self._servidor.listen(16)
        self.porta = self._servidor.getsockname()[1]
        self._rodando = False
        self._fio = None
        self.recusas = 0

    def iniciar(self) -> None:
        self._rodando = True
        self._fio = threading.Thread(target=self._aceitar, daemon=True)
        self._fio.start()

    def parar(self) -> None:
        self._rodando = False
        try:
            self._servidor.close()
        except OSError:
            pass

    def _aceitar(self) -> None:
        while self._rodando:
            try:
                cliente, _ = self._servidor.accept()
            except OSError:
                return
            threading.Thread(target=self._atender, args=(cliente,),
                             daemon=True).start()

    def _atender(self, cliente: socket.socket) -> None:
        sessao = aparelho = None
        anexou = False
        try:
            linha = self._ler_linha(cliente)
            pedido = json.loads(linha.decode("utf-8"))
            if _tem_segredo(pedido):
                self.recusas += 1
                return
            sessao = str(pedido.get("sessao") or "")
            aparelho = str(pedido.get("aparelho") or "")
            prova = pedido.get("prova")
            transporte = TransporteSoquete(cliente)
            # A guarda recusa ANTES de tocar no núcleo: sem a prova
            # certa, o transporte legítimo segue intacto.
            self._guarda.anexar(sessao, aparelho, prova, transporte)
            anexou = True
            while True:
                pacote = TransporteSoquete.ler_pacote(
                    cliente, TETO_PACOTE_PADRAO)
                if pacote is None:
                    break
                self._rele.encaminhar(sessao, aparelho, pacote)
        except Exception:
            if not anexou:
                self.recusas += 1
        finally:
            try:
                cliente.close()
            except OSError:
                pass
            if anexou and sessao and aparelho:
                self._rele.desanexar(sessao, aparelho)
                self._guarda.esquecer(sessao)

    @staticmethod
    def _ler_linha(soquete: socket.socket, teto: int = 4096) -> bytes:
        dados = b""
        while not dados.endswith(b"\n"):
            pedaco = soquete.recv(1)
            if not pedaco:
                raise ErroIntegracaoRele("conexao_fechada")
            dados += pedaco
            if len(dados) > teto:
                raise ErroIntegracaoRele("apresentacao_muito_grande")
        return dados.strip()


class ServidorReleUdpGuardado(ServidorReleUdp):
    """Volta UDP do relé com apresentação por prova de posse.

    A mensagem `apresentar` passa a exigir `prova`; o resto (amarração
    de origem, repasse cego, saída) segue a volta UDP original, mas o
    anexo passa pela guarda e o fim da sessão apaga as provas.
    """

    def __init__(self, guarda, transporte=None, teto=None):
        if guarda is None:
            raise ErroIntegracaoRele("guarda_ausente")
        kwargs = {}
        if teto is not None:
            kwargs["teto"] = teto
        super().__init__(guarda._rele, transporte=transporte, **kwargs)
        self._guarda = guarda

    def _apresentar(self, mensagem: dict, endereco) -> None:
        sessao = str(mensagem.get("sessao", "")).strip()
        aparelho = str(mensagem.get("aparelho", "")).strip()
        if not sessao or not aparelho:
            self.recusados += 1
            self._erro(endereco, "dados_faltando")
            return
        chave = (sessao, aparelho)
        with self._trava:
            origem_atual = self._amarras.get(chave)
            if origem_atual is not None and origem_atual != endereco:
                self.recusados += 1
                self._erro(endereco, "aparelho_ja_amarrado")
                return
            dono = self._por_origem.get(endereco)
            if dono is not None and dono != chave:
                self.recusados += 1
                self._erro(endereco, "origem_ja_amarrada")
                return
            transporte = self._transportes.get(chave)
            if transporte is None:
                transporte = TransporteUdpRele(self, endereco)
                self._transportes[chave] = transporte
            else:
                transporte.endereco = endereco
                transporte.fechado = False
        try:
            self._guarda.anexar(sessao, aparelho,
                                 mensagem.get("prova"), transporte)
        except Exception as exc:
            with self._trava:
                self._transportes.pop(chave, None)
            self.recusados += 1
            self._erro(endereco,
                       getattr(exc, "motivo", "apresentacao_recusada"))
            return
        with self._trava:
            self._amarras[chave] = endereco
            self._por_origem[endereco] = chave
        self._enviar_json({"tipo": "apresentado", "sessao": sessao},
                          endereco)

    def _sair(self, endereco) -> None:
        with self._trava:
            chave = self._por_origem.get(endereco)
        super()._sair(endereco)
        if chave is not None:
            self._guarda.esquecer(chave[0])

# -*- coding: utf-8 -*-
"""Servidor de relé de tráfego do Virtux Desk recriado (o nosso hbbr).

Código novo e original, escrito a partir da ESPEC-RECRIACAO-02: quando a
conexão direta entre dois aparelhos não é possível, os dois se ligam a
este servidor com o código de sessão que o servidor de encontro pareou,
e o relé só repassa os pacotes de um lado pro outro.

O relé é cego de propósito: o tráfego da sessão já vai cifrado de ponta
a ponta, então aqui os pacotes são bytes opacos — nunca abertos, nunca
registrados em log, só contados (pacotes e bytes por direção) pra
estatística e pros tetos de proteção.

Um transporte é qualquer objeto com:
  - enviar(dados: bytes) -> None
  - fechar() -> None            (opcional)

Biblioteca padrão apenas.
"""

from __future__ import annotations

import json
import socket
import struct
import threading
import time
from dataclasses import dataclass, field

__all__ = [
    "ErroRele",
    "ServidorRele",
    "SessaoRele",
    "TransporteMemoria",
    "TransporteSoquete",
    "ServidorReleTcp",
    "TETO_PACOTE_PADRAO",
]

# Teto de um pacote só: acima disso é erro de protocolo, não tráfego.
TETO_PACOTE_PADRAO = 4 * 1024 * 1024
# Prazo padrão pra os dois lados aparecerem depois do pareamento:
# 30 s, como no desenho original (ESPEC-02 §4.4).
PRAZO_PAREAMENTO_PADRAO = 30.0


class ErroRele(Exception):
    """Recusa do relé, com o motivo em linguagem de protocolo."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


@dataclass
class SessaoRele:
    """Estado de uma sessão de relé entre dois aparelhos."""

    sessao: str
    lado_a: str
    lado_b: str
    criada_em: float
    expira_em: float
    estado: str = "aguardando"  # aguardando -> ativa -> encerrada
    transportes: dict = field(default_factory=dict)
    pacotes_a_para_b: int = 0
    pacotes_b_para_a: int = 0
    bytes_a_para_b: int = 0
    bytes_b_para_a: int = 0
    motivo_fim: str = ""

    def outro_lado(self, aparelho: str) -> str:
        return self.lado_b if aparelho == self.lado_a else self.lado_a

    def participantes(self) -> tuple:
        return (self.lado_a, self.lado_b)


class ServidorRele:
    """Núcleo do relé: sessões pareadas, repasse cego e tetos.

    `agora` é injetável pra teste. `ao_encerrar(sessao, motivo)` é um
    aviso opcional chamado uma única vez quando a sessão termina.
    """

    def __init__(
        self,
        agora=time.monotonic,
        teto_pacote: int = TETO_PACOTE_PADRAO,
        teto_bytes_sessao: int = 0,
        prazo_pareamento: float = PRAZO_PAREAMENTO_PADRAO,
        ao_encerrar=None,
    ):
        if teto_pacote <= 0:
            raise ValueError("teto_pacote precisa ser positivo")
        if teto_bytes_sessao < 0:
            raise ValueError("teto_bytes_sessao não pode ser negativo")
        if prazo_pareamento <= 0:
            raise ValueError("prazo_pareamento precisa ser positivo")
        self._agora = agora
        self._teto_pacote = int(teto_pacote)
        self._teto_bytes = int(teto_bytes_sessao)
        self._prazo = float(prazo_pareamento)
        self._ao_encerrar = ao_encerrar
        self._sessoes: dict[str, SessaoRele] = {}
        self._trava = threading.Lock()

    # -- ciclo de vida da sessão -------------------------------------

    def registrar_sessao(self, sessao: str, lado_a: str, lado_b: str) -> SessaoRele:
        """Cria a sessão a partir do pareamento do servidor de encontro."""
        sessao = (sessao or "").strip()
        lado_a = (lado_a or "").strip()
        lado_b = (lado_b or "").strip()
        if not sessao or not lado_a or not lado_b:
            raise ErroRele("dados_faltando")
        if lado_a == lado_b:
            raise ErroRele("mesmo_aparelho")
        with self._trava:
            atual = self._sessoes.get(sessao)
            if atual is not None and atual.estado != "encerrada":
                if atual.participantes() == (lado_a, lado_b) or atual.participantes() == (lado_b, lado_a):
                    return atual
                raise ErroRele("sessao_em_uso")
            agora = self._agora()
            nova = SessaoRele(
                sessao=sessao,
                lado_a=lado_a,
                lado_b=lado_b,
                criada_em=agora,
                expira_em=agora + self._prazo,
            )
            self._sessoes[sessao] = nova
            return nova

    def anexar(self, sessao: str, aparelho: str, transporte) -> SessaoRele:
        """Liga o transporte de um dos lados à sessão."""
        with self._trava:
            s = self._sessao_viva(sessao)
            if aparelho not in s.participantes():
                raise ErroRele("nao_participante")
            antigo = s.transportes.get(aparelho)
            s.transportes[aparelho] = transporte
            if len(s.transportes) == 2:
                s.estado = "ativa"
            resultado = s
        if antigo is not None and antigo is not transporte:
            self._fechar_transporte(antigo)
        return resultado

    def desanexar(self, sessao: str, aparelho: str, motivo: str = "lado_saiu") -> None:
        """Um lado caiu ou saiu: a sessão termina pros dois."""
        with self._trava:
            s = self._sessoes.get(sessao)
            if s is None or s.estado == "encerrada":
                return
            transportes = list(s.transportes.values())
            self._encerrar(s, motivo)
        for t in transportes:
            self._fechar_transporte(t)

    def varrer(self) -> int:
        """Encerra sessões que passaram do prazo de pareamento."""
        vencidas = []
        with self._trava:
            agora = self._agora()
            for s in self._sessoes.values():
                if s.estado == "aguardando" and agora > s.expira_em:
                    vencidas.append(s)
                    self._encerrar(s, "prazo_pareamento")
        for s in vencidas:
            for t in list(s.transportes.values()):
                self._fechar_transporte(t)
        return len(vencidas)

    # -- repasse ------------------------------------------------------

    def encaminhar(self, sessao: str, de: str, dados: bytes) -> int:
        """Repassa um pacote pro outro lado. Devolve o tamanho repassado."""
        if not isinstance(dados, (bytes, bytearray)):
            raise ErroRele("pacote_invalido")
        if len(dados) > self._teto_pacote:
            raise ErroRele("pacote_maior_que_o_teto")
        with self._trava:
            s = self._sessao_viva(sessao)
            if de not in s.participantes():
                raise ErroRele("nao_participante")
            if s.estado != "ativa":
                raise ErroRele("sessao_nao_ativa")
            destino = s.outro_lado(de)
            transporte = s.transportes.get(destino)
            if transporte is None:
                raise ErroRele("par_sem_transporte")
            total = s.bytes_a_para_b + s.bytes_b_para_a + len(dados)
            if self._teto_bytes and total > self._teto_bytes:
                estouro = s
                transportes = list(s.transportes.values())
            else:
                estouro = None
                transportes = []
                if de == s.lado_a:
                    s.pacotes_a_para_b += 1
                    s.bytes_a_para_b += len(dados)
                else:
                    s.pacotes_b_para_a += 1
                    s.bytes_b_para_a += len(dados)
        if estouro is not None:
            with self._trava:
                self._encerrar(estouro, "teto_bytes")
            for t in transportes:
                self._fechar_transporte(t)
            raise ErroRele("teto_bytes_da_sessao")
        transporte.enviar(bytes(dados))
        return len(dados)

    # -- visão --------------------------------------------------------

    def visao(self, sessao: str) -> dict:
        """Retrato da sessão só com contadores — nunca com conteúdo."""
        with self._trava:
            s = self._sessoes.get(sessao)
            if s is None:
                raise ErroRele("sessao_desconhecida")
            return {
                "sessao": s.sessao,
                "estado": s.estado,
                "lados": [s.lado_a, s.lado_b],
                "conectados": sorted(s.transportes.keys()),
                "pacotes_a_para_b": s.pacotes_a_para_b,
                "pacotes_b_para_a": s.pacotes_b_para_a,
                "bytes_a_para_b": s.bytes_a_para_b,
                "bytes_b_para_a": s.bytes_b_para_a,
                "motivo_fim": s.motivo_fim,
            }

    def total_sessoes(self) -> int:
        with self._trava:
            return sum(1 for s in self._sessoes.values() if s.estado != "encerrada")

    # -- internos -----------------------------------------------------

    def _sessao_viva(self, sessao: str) -> SessaoRele:
        s = self._sessoes.get(sessao)
        if s is None:
            raise ErroRele("sessao_desconhecida")
        if s.estado == "encerrada":
            raise ErroRele("sessao_encerrada")
        return s

    def _encerrar(self, s: SessaoRele, motivo: str) -> None:
        if s.estado == "encerrada":
            return
        s.estado = "encerrada"
        s.motivo_fim = motivo
        s.transportes.clear()
        if self._ao_encerrar is not None:
            self._ao_encerrar(s.sessao, motivo)

    @staticmethod
    def _fechar_transporte(transporte) -> None:
        fechar = getattr(transporte, "fechar", None)
        if callable(fechar):
            try:
                fechar()
            except Exception:
                pass


class TransporteMemoria:
    """Transporte de teste: guarda o que recebeu, sem rede."""

    def __init__(self):
        self.recebidos: list[bytes] = []
        self.fechado = False

    def enviar(self, dados: bytes) -> None:
        if self.fechado:
            raise ErroRele("transporte_fechado")
        self.recebidos.append(bytes(dados))

    def fechar(self) -> None:
        self.fechado = True


class TransporteSoquete:
    """Transporte TCP com moldura de 4 bytes (tamanho, big-endian)."""

    def __init__(self, soquete: socket.socket):
        self._soquete = soquete
        self._trava = threading.Lock()
        self.fechado = False

    def enviar(self, dados: bytes) -> None:
        with self._trava:
            if self.fechado:
                raise ErroRele("transporte_fechado")
            self._soquete.sendall(struct.pack(">I", len(dados)) + dados)

    def fechar(self) -> None:
        self.fechado = True
        try:
            self._soquete.close()
        except OSError:
            pass

    @staticmethod
    def ler_pacote(soquete: socket.socket, teto: int) -> bytes | None:
        cabeca = TransporteSoquete._ler_exato(soquete, 4)
        if cabeca is None:
            return None
        (tamanho,) = struct.unpack(">I", cabeca)
        if tamanho > teto:
            raise ErroRele("pacote_maior_que_o_teto")
        corpo = TransporteSoquete._ler_exato(soquete, tamanho)
        if corpo is None:
            return None
        return corpo

    @staticmethod
    def _ler_exato(soquete: socket.socket, n: int) -> bytes | None:
        partes = []
        falta = n
        while falta > 0:
            pedaco = soquete.recv(falta)
            if not pedaco:
                return None
            partes.append(pedaco)
            falta -= len(pedaco)
        return b"".join(partes)


class TransporteCru:
    """Transporte de fluxo cru (pós-pareamento da §4.4): sem moldura."""

    def __init__(self, soquete: socket.socket):
        self._soquete = soquete
        self._trava = threading.Lock()
        self.fechado = False

    def enviar(self, dados: bytes) -> None:
        with self._trava:
            if self.fechado:
                raise ErroRele("transporte_fechado")
            self._soquete.sendall(dados)

    def fechar(self) -> None:
        self.fechado = True
        try:
            self._soquete.close()
        except OSError:
            pass


class ServidorReleTcp:
    """Sobe o relé em TCP (porta padrão 21117).

    Cliente de relay da ESPEC-02 §4.4: a PRIMEIRA mensagem é um
    envelope enquadrado de rendezvous com `RequestRelay` (uuid da
    sessão; nesta recriação o campo `id` da apresentação carrega o
    id de quem se apresenta, pra conferir a participação na sessão
    registrada pelo encontro). Depois do pareamento o canal vira
    FLUXO CRU: os bytes são copiados de um lado pro outro sem
    interpretação nem moldura própria do relé.

    Compatibilidade: apresentação antiga em linha JSON
    {"sessao": ..., "aparelho": ...} seguida de pacotes com a
    moldura de TransporteSoquete continua aceita.

    Um fio de manutenção chama `varrer()` do núcleo a cada segundo:
    sessão aguardando além do prazo de pareamento expira sozinha,
    sem precisar de tráfego pra ser limpa.
    """

    def __init__(self, rele: ServidorRele, host: str = "127.0.0.1",
                 porta: int = 21117):
        self.rele = rele
        self.host = host
        self._servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._servidor.bind((host, porta))
        self._servidor.listen(16)
        self.porta = self._servidor.getsockname()[1]
        self._rodando = False
        self._fio = None
        self._fio_varredura = None

    def iniciar(self) -> None:
        self._rodando = True
        self._fio = threading.Thread(target=self._aceitar, daemon=True)
        self._fio.start()
        self._fio_varredura = threading.Thread(target=self._varrer,
                                               daemon=True)
        self._fio_varredura.start()

    def _varrer(self) -> None:
        while self._rodando:
            time.sleep(1.0)
            try:
                self.rele.varrer()
            except Exception:
                pass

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
            threading.Thread(target=self._atender, args=(cliente,), daemon=True).start()

    def _atender(self, cliente: socket.socket) -> None:
        sessao = aparelho = None
        try:
            primeiro = cliente.recv(1, socket.MSG_PEEK)
            if not primeiro:
                return
            if primeiro == b"{":
                self._atender_legado(cliente)
                return
            sessao, aparelho, resto = self._ler_apresentacao(cliente)
            transporte = TransporteCru(cliente)
            self.rele.anexar(sessao, aparelho, transporte)
            if resto:
                self.rele.encaminhar(sessao, aparelho, resto)
            while True:
                pedaco = cliente.recv(65536)
                if not pedaco:
                    break
                self.rele.encaminhar(sessao, aparelho, pedaco)
        except Exception:
            pass
        finally:
            try:
                cliente.close()
            except OSError:
                pass
            if sessao and aparelho:
                self.rele.desanexar(sessao, aparelho)

    def _ler_apresentacao(self, cliente: socket.socket):
        """Lê o primeiro quadro enquadrado e abre o RequestRelay."""
        import sys
        from pathlib import Path
        for sub in ("fundacao", "transporte"):
            caminho = str(Path(__file__).resolve().parent.parent / sub)
            if caminho not in sys.path:
                sys.path.insert(0, caminho)
        from vd_enquadramento import Decodificador
        from vd_codificacao import decodificar_envelope
        import vd_servidor_encontro as _enc
        decodificador = Decodificador()
        pacotes = []
        while not pacotes:
            pedaco = cliente.recv(65536)
            if not pedaco:
                raise ErroRele("conexao_fechada")
            pacotes = decodificador.alimentar(pedaco)
        nome, valores = decodificar_envelope(pacotes[0])
        if nome != "RequestRelay":
            raise ErroRele("apresentacao_invalida")
        spec = _enc.normalizar_entrada(nome, valores)
        sessao = str(spec.get("uuid") or "")
        aparelho = str(spec.get("id") or "")
        if not sessao or not aparelho:
            raise ErroRele("apresentacao_invalida")
        return sessao, aparelho, b""

    def _atender_legado(self, cliente: socket.socket) -> None:
        sessao = aparelho = None
        try:
            linha = self._ler_linha(cliente)
            pedido = json.loads(linha.decode("utf-8"))
            sessao = str(pedido["sessao"])
            aparelho = str(pedido["aparelho"])
            transporte = TransporteSoquete(cliente)
            self.rele.anexar(sessao, aparelho, transporte)
            while True:
                pacote = TransporteSoquete.ler_pacote(cliente, TETO_PACOTE_PADRAO)
                if pacote is None:
                    break
                self.rele.encaminhar(sessao, aparelho, pacote)
        except Exception:
            pass
        finally:
            try:
                cliente.close()
            except OSError:
                pass
            if sessao and aparelho:
                self.rele.desanexar(sessao, aparelho)

    @staticmethod
    def _ler_linha(soquete: socket.socket, teto: int = 4096) -> bytes:
        dados = b""
        while not dados.endswith(b"\n"):
            pedaco = soquete.recv(1)
            if not pedaco:
                raise ErroRele("conexao_fechada")
            dados += pedaco
            if len(dados) > teto:
                raise ErroRele("apresentacao_muito_grande")
        return dados.strip()



def main() -> None:
    """Sobe o relé sozinho na porta padrão 21117 (o desenho completo,
    com encontro e teste de NAT juntos, é o vd_servidor_principal)."""
    import argparse
    parser = argparse.ArgumentParser(
        description="Servidor de rele do Virtux Desk (recriacao)")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--porta", type=int, default=21117)
    parser.add_argument("--prazo-pareamento", type=float,
                        default=PRAZO_PAREAMENTO_PADRAO)
    args = parser.parse_args()
    rele = ServidorRele(prazo_pareamento=args.prazo_pareamento)
    servidor = ServidorReleTcp(rele, host=args.host, porta=args.porta)
    servidor.iniciar()
    print(f"Servidor de rele ouvindo em {args.host}:{servidor.porta} "
          f"(prazo de pareamento {args.prazo_pareamento}s)")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        servidor.parar()


if __name__ == "__main__":
    main()

"""Processo companheiro do assistente de IA do Virtux Desk.

Modulo original do projeto de recriacao do Virtux Desk, escrito a partir
da ESPEC-RECRIACAO-04 (secoes 2, 4 e 9). Nenhum codigo de outro projeto
foi copiado.

O companheiro e a peca que, numa sessao, recebe o pedido do prestador,
pede um plano, passa cada comando pelo portao de seguranca e so entao
entrega o comando ao executor. Nesta versao o executor padrao e o
dry-run: ele registra onde agiria e nao injeta nada. Um executor real
entra depois, por injecao, sem mudar este arquivo.

Travas que este modulo garante, sempre falhando fechado:

- a captura so aceita quadros da janela da sessao informada na abertura;
  quadro de outra janela, de outro processo ou de um processo cujo
  instante de criacao mudou (pid reutilizado) e recusado e para tudo;
- campo de senha nunca entra no quadro nem no log: quadro que declare
  um elemento desse tipo e recusado antes do planejamento;
- acao irreversivel (enviar, apagar, pagar, comprar, fechar, digitar
  credencial) nao executa sem confirmacao explicita do prestador;
- parada total: parar(), a retomada de controle pelo prestador e dois
  Esc em ate 1 segundo interrompem entre um comando e o proximo,
  soltando o que estiver pendente de confirmacao.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from vd_assistente_config import ConfigAssistente

# Gramatica enxuta de comandos, um por linha, na nossa formulacao.
COMANDOS_SIMPLES = ("mover", "clicar", "arrastar", "rolar", "esperar",
                    "inspecionar", "falar", "encerrar")
COMANDOS_COM_TEXTO = ("digitar", "pressionar")
COMANDOS_VALIDOS = COMANDOS_SIMPLES + COMANDOS_COM_TEXTO

# Palavras que marcam uma acao como irreversivel quando aparecem no
# comando ou na sua justificativa. A lista e curta de proposito: na
# duvida o portao nao bloqueia o trivial, mas estes verbos sempre pedem
# confirmacao do prestador.
_VERBOS_IRREVERSIVEIS = (
    "enviar", "apagar", "excluir", "deletar", "pagar", "comprar",
    "fechar", "encerrar conta", "formatar", "enviar mensagem",
)
_RE_CREDENCIAL = re.compile(r"(senha|password|credencial|token secreto)",
                            re.IGNORECASE)


@dataclass
class JanelaSessao:
    """Identidade da unica janela que o assistente pode enxergar."""

    janela_id: str
    processo_id: int
    criado_em: float  # instante de criacao do processo, anti pid-reuso
    titulo: str = ""

    def mesma_janela(self, outra: "JanelaSessao") -> bool:
        return (self.janela_id == outra.janela_id
                and self.processo_id == outra.processo_id
                and self.criado_em == outra.criado_em)


@dataclass
class QuadroSessao:
    """Um quadro ja recortado pelo hospedeiro, so da janela da sessao."""

    janela: JanelaSessao
    largura: int
    altura: int
    resumo: str = ""
    elementos: tuple = ()  # dicts com papel/rotulo; senha nunca entra
    tem_campo_senha: bool = False


@dataclass
class PassoPlano:
    comando: str
    linha: str
    irreversivel: bool = False
    motivo_risco: str = ""


class ExecutorDryRun:
    """Executor padrao: registra a intencao e nao injeta nada."""

    def __init__(self) -> None:
        self.executados: list[str] = []

    def executar(self, passo: PassoPlano) -> str:
        self.executados.append(passo.linha)
        return "registrado em dry-run, nada injetado"


def analisar_linha(linha: str) -> PassoPlano:
    """Valida uma linha de comando e classifica o risco dela."""
    texto = (linha or "").strip()
    if not texto:
        raise ValueError("linha de comando vazia")
    comando = texto.split(None, 1)[0].lower()
    if comando not in COMANDOS_VALIDOS:
        raise ValueError("comando desconhecido: %r" % comando)
    if comando in COMANDOS_COM_TEXTO and len(texto.split(None, 1)) < 2:
        raise ValueError("comando %s pede um argumento" % comando)
    motivo = ""
    if _RE_CREDENCIAL.search(texto):
        motivo = "menciona credencial"
    else:
        minusculo = texto.lower()
        for verbo in _VERBOS_IRREVERSIVEIS:
            if verbo in minusculo:
                motivo = "verbo irreversivel: %s" % verbo
                break
        if comando == "encerrar" and "sess" not in minusculo and "tarefa" not in minusculo:
            # 'encerrar' sozinho pode fechar app/janela: pede confirmacao.
            # 'encerrar a tarefa/a sessao' e o fim normal do plano.
            if not motivo:
                motivo = "encerrar sem alvo claro"
    return PassoPlano(comando=comando, linha=texto,
                      irreversivel=bool(motivo), motivo_risco=motivo)


class CompanheiroAssistente:
    """Supervisiona um pedido do inicio a parada, passo a passo."""

    def __init__(self, config: ConfigAssistente | None = None,
                 planejador=None, executor=None) -> None:
        self.config = config or ConfigAssistente.carregar()
        # planejador: chamavel (pedido, quadro) -> lista de linhas.
        # Sem planejador, o companheiro so valida e nao inventa plano.
        self.planejador = planejador
        self.executor = executor or ExecutorDryRun()
        self.estado = "parado"  # parado|planejando|aguardando-confirmacao|executando|interrompido
        self.janela: JanelaSessao | None = None
        self._parar_pedido = False
        self._pendente: PassoPlano | None = None
        self._restantes: list[PassoPlano] = []
        self._historico: list[dict] = []
        self._ultimo_esc: float = 0.0

    # ----- log ------------------------------------------------------
    def _registrar(self, mensagem: str) -> None:
        caminho = self.config.caminho_log
        caminho.parent.mkdir(parents=True, exist_ok=True)
        from datetime import datetime
        linha = "[%s] companheiro: %s\n" % (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"), mensagem)
        with caminho.open("a", encoding="utf-8") as arq:
            arq.write(linha)

    # ----- captura restrita ------------------------------------------
    def abrir_sessao(self, janela: JanelaSessao) -> dict:
        if self.config.capture_scope != "session-window":
            self._registrar("abrir recusado: escopo fora da janela da sessao")
            return {"ok": False, "motivo": "escopo de captura nao restrito a sessao"}
        self.janela = janela
        self.estado = "parado"
        self._registrar("sessao aberta na janela %s (pid %s)"
                        % (janela.janela_id, janela.processo_id))
        return {"ok": True, "janela": janela.janela_id}

    def validar_quadro(self, quadro: QuadroSessao) -> str:
        """Devolve '' se o quadro pode ser usado; senao, o motivo."""
        if self.janela is None:
            return "nenhuma sessao aberta"
        if not self.janela.mesma_janela(quadro.janela):
            return "quadro fora da janela da sessao (falha fechada)"
        if quadro.tem_campo_senha:
            return "quadro contem campo de senha e foi descartado"
        for elemento in quadro.elementos:
            papel = str(elemento.get("papel", "")).lower()
            if "senha" in papel or "password" in papel:
                return "elemento de senha presente no quadro"
        if quadro.largura <= 0 or quadro.altura <= 0:
            return "quadro sem dimensoes"
        return ""

    # ----- parada total -----------------------------------------------
    def parar(self, motivo: str = "parada pedida pelo prestador") -> dict:
        self._parar_pedido = True
        self._pendente = None
        self._restantes = []
        self.estado = "interrompido"
        self._registrar("parada total: %s" % motivo)
        return {"ok": True, "estado": self.estado}

    def retomar_controle(self) -> dict:
        """Mouse ou teclado do prestador chamam isto: ele vence sempre."""
        return self.parar("prestador retomou o controle")

    def sinalizar_escape(self, agora: float | None = None) -> bool:
        """Dois Esc em ate 1 s param tudo. Devolve True se parou."""
        instante = time.monotonic() if agora is None else agora
        if self._ultimo_esc and instante - self._ultimo_esc <= 1.0:
            self.parar("Esc duas vezes")
            self._ultimo_esc = 0.0
            return True
        self._ultimo_esc = instante
        return False

    # ----- confirmacao --------------------------------------------------
    def confirmar_pendente(self) -> dict:
        if self.estado != "aguardando-confirmacao" or self._pendente is None:
            return {"ok": False, "motivo": "nada aguardando confirmacao"}
        passo, self._pendente = self._pendente, None
        self._registrar("confirmado pelo prestador: %s" % passo.linha)
        resultado = self._executar_passo(passo)
        return {"ok": True, "executado": resultado,
                "continuacao": self._continuar()}

    def recusar_pendente(self) -> dict:
        if self._pendente is None:
            return {"ok": False, "motivo": "nada aguardando confirmacao"}
        self._registrar("recusado pelo prestador: %s" % self._pendente.linha)
        self._pendente = None
        return {"ok": True, "continuacao": self._continuar()}

    # ----- execucao -----------------------------------------------------
    def _executar_passo(self, passo: PassoPlano) -> str:
        resultado = self.executor.executar(passo)
        self._historico.append({"linha": passo.linha, "resultado": resultado})
        return resultado

    def _continuar(self) -> dict:
        while self._restantes and not self._parar_pedido:
            passo = self._restantes.pop(0)
            if passo.irreversivel:
                self._pendente = passo
                self.estado = "aguardando-confirmacao"
                self._registrar("aguardando confirmacao: %s (%s)"
                                % (passo.linha, passo.motivo_risco))
                return {"estado": self.estado, "pendente": passo.linha}
            self._executar_passo(passo)
        self.estado = "interrompido" if self._parar_pedido else "parado"
        return {"estado": self.estado, "passos": len(self._historico)}

    def atender(self, pedido: str, quadro: QuadroSessao) -> dict:
        pedido = (pedido or "").strip()
        if not pedido:
            return {"ok": False, "motivo": "pedido vazio"}
        if not self.config.enabled:
            return {"ok": False, "motivo": "assistente desligado"}
        motivo = self.validar_quadro(quadro)
        if motivo:
            self.parar(motivo)
            return {"ok": False, "motivo": motivo}
        if self.planejador is None:
            self._registrar("sem planejador ligado: pedido registrado, nada planejado")
            return {"ok": False, "motivo": "nenhum planejador ligado"}
        self._parar_pedido = False
        self._historico = []
        self.estado = "planejando"
        self._registrar("pedido recebido: %s" % pedido)
        try:
            linhas = self.planejador(pedido, quadro)
            passos = [analisar_linha(linha) for linha in linhas if str(linha).strip()]
        except ValueError as erro:
            self.parar("plano invalido: %s" % erro)
            return {"ok": False, "motivo": "plano invalido: %s" % erro}
        self._restantes = passos
        self.estado = "executando"
        resultado = self._continuar()
        return {"ok": True, "estado": resultado["estado"],
                "passos_executados": len(self._historico),
                "pendente": self._pendente.linha if self._pendente else ""}

    def status(self) -> dict:
        return {
            "estado": self.estado,
            "janela": self.janela.janela_id if self.janela else "",
            "escopo": self.config.capture_scope,
            "pendente_confirmacao": self._pendente.linha if self._pendente else "",
            "passos_executados": len(self._historico),
            "historico": list(self._historico),
        }

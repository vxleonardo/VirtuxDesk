"""Ligação do QoS ao ritmo e ao codificador — Virtux Desk (recriação).

Escrito do zero a partir da ESPEC-RECRIACAO-03 §7 e da pendência
registrada no README do servidor: o `ControladorQos` calculava
`parametros()` (FPS e taxa de bits a partir do atraso medido), mas
nada aplicava esse resultado — o ritmo seguia com o FPS fixo de
construção e o codificador nunca via a taxa.

Esta peça fecha o circuito, sem fingir destino que não existe:

- FPS vai pro ritmo de quadros: alvo e atual ajustados, travados na
  faixa que o próprio ritmo aceita (1 a 60); quando o QoS pede fora
  dessa faixa, o valor aplicado é o limite e o ajuste fica contado
  no resumo, nunca escondido.
- Taxa de bits vai pro codificador SOMENTE se ele expuser
  `definir_taxa(taxa_bps)` ou `definir_parametros(parametros)`;
  o `CodificadorServidor` expõe os dois (ciclo de 20/12/2026 20:42)
  e repassa pro backend real, então a taxa é aplicada de verdade;
  um codificador sem esse destino segue registrado como pendente
  no resumo — visível, nunca aplicado em silêncio.
- `registrar_atraso()` alimenta a sonda a partir do test_delay da
  sessão e `ciclo()` avalia e aplica de uma vez.

Tudo injetável e falhando fechado: sem controlador, ciclo e sonda
recusam; nome de espectador com cara de segredo é recusado; destino
que levanta exceção conta como falha e não derruba a ligação.
"""
import re

_SEGREDO = re.compile(
    r"(senha|password|passwd|token|segredo|secret|api[_-]?key|"
    r"chave\s+de\s+api|bearer\s)", re.IGNORECASE)


def _recusar_segredo(rotulo):
    if isinstance(rotulo, str) and _SEGREDO.search(rotulo):
        raise ValueError("rotulo com cara de segredo recusado")


class LigacaoQos:
    """Aplica parametros() do ControladorQos nos destinos reais."""

    def __init__(self, controlador, ritmo=None, codificador=None):
        if controlador is None:
            raise ValueError("controlador de QoS e obrigatorio")
        self._qos = controlador
        self._ritmo = ritmo
        self._codificador = codificador
        self._ultimos = None
        self.aplicacoes = 0
        self.ajustes_faixa = 0
        self.taxas_aplicadas = 0
        self.taxas_sem_destino = 0
        self.falhas_destino = 0
        self.sondas = 0

    # -- entrada: sonda da sessão --------------------------------------
    def registrar_atraso(self, nome, atraso_ms, agora=None):
        """Atraso medido (test_delay) de um espectador."""
        _recusar_segredo(nome)
        self._qos.registrar_sonda(nome, atraso_ms, agora=agora)
        self.sondas += 1

    def registrar_sem_resposta(self, nome, agora=None):
        _recusar_segredo(nome)
        self._qos.registrar_sem_resposta(nome, agora=agora)
        self.sondas += 1

    # -- aplicação -------------------------------------------------------
    def _aplicar_fps(self, parametros):
        ritmo = self._ritmo
        if ritmo is None:
            return "sem_ritmo"
        alvo = int(parametros["fps_alvo"])
        atual = int(parametros["fps"])
        minimo = int(getattr(ritmo, "fps_minimo", 1))
        teto = 60  # faixa que o RitmoQuadros aceita na construção
        novo_alvo = max(minimo, min(teto, alvo))
        novo_atual = max(minimo, min(teto, atual))
        if novo_alvo != alvo or novo_atual != atual:
            self.ajustes_faixa += 1
        try:
            ritmo.fps_alvo = novo_alvo
            ritmo.fps_atual = novo_atual
        except Exception:
            self.falhas_destino += 1
            return "ritmo_falhou"
        return "ritmo"

    def _aplicar_taxa(self, parametros):
        cod = self._codificador
        if cod is None:
            self.taxas_sem_destino += 1
            return "sem_codificador"
        definir_taxa = getattr(cod, "definir_taxa", None)
        definir_param = getattr(cod, "definir_parametros", None)
        try:
            if callable(definir_taxa):
                definir_taxa(int(parametros["taxa_bps"]))
            elif callable(definir_param):
                definir_param(dict(parametros))
            else:
                self.taxas_sem_destino += 1
                return "codificador_sem_destino"
        except Exception:
            self.falhas_destino += 1
            return "codificador_falhou"
        self.taxas_aplicadas += 1
        return "codificador"

    def aplicar(self, agora=None):
        """Avalia o QoS e empurra o resultado pros destinos."""
        parametros = self._qos.avaliar(agora=agora)
        destinos = {"fps": self._aplicar_fps(parametros),
                    "taxa": self._aplicar_taxa(parametros)}
        self._ultimos = dict(parametros)
        self.aplicacoes += 1
        return {"parametros": dict(parametros), "destinos": destinos}

    def ciclo(self, agora=None):
        """Um ciclo completo: é o aplicar() com nome de laço."""
        return self.aplicar(agora=agora)

    # -- saída -----------------------------------------------------------
    def ultimos_parametros(self):
        return dict(self._ultimos) if self._ultimos is not None else None

    def resumo(self):
        return {"aplicacoes": self.aplicacoes, "sondas": self.sondas,
                "ajustes_faixa": self.ajustes_faixa,
                "taxas_aplicadas": self.taxas_aplicadas,
                "taxas_sem_destino": self.taxas_sem_destino,
                "falhas_destino": self.falhas_destino,
                "tem_ritmo": self._ritmo is not None,
                "tem_codificador": self._codificador is not None,
                "ultimos": self.ultimos_parametros()}

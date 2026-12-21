# -*- coding: utf-8 -*-
"""Distribuição das provas do relé pela sinalização do Virtux Desk.

Código novo e original, escrito a partir da ESPEC-RECRIACAO-02 §4.4 e
da pendência registrada nas rodadas de 20/12/2026 21:02 e 21:22: a
guarda de prova de posse (`vd_servidor_rele_prova.GuardaRele`) emite
uma prova por lado no pareamento e as voltas guardadas do relé já
exigem essa prova pra anexar — mas a SINALIZAÇÃO não distribuía
prova nenhuma. O `ServidorEncontro.relay_entrar` montava os dois
`relay_pareado` (o do criador, enviado pelo escritor dele, e o do
segundo lado, devolvido na resposta) sem o campo `prova_rele`, e o
`PareamentoComProvas` do integrador, que separa as provas, não era
chamado por caminho de sinalização nenhum: ele próprio chamava
`relay_entrar`, que já avisava o criador ANTES de existir prova.
Na prática, um aparelho pareado de verdade não tinha como saber a
própria prova pra se apresentar ao relé guardado.

Este módulo é a distribuição que faltava, ligada DENTRO do núcleo
do encontro, no instante do pareamento:

- `DistribuidorProvasRele(guarda)`: adaptador chamável com o
  contrato `(sessao, criador, segundo) -> {criador: prova,
  segundo: prova}`. Ele delega o registro à guarda (que registra a
  sessão no núcleo do relé e emite as provas guardando só o
  sha256) e devolve o mapa por aparelho. Erro da guarda sobe como
  está: quem chama decide a falha.
- `ligar(encontro, guarda)`: monta o distribuidor e o instala no
  encontro (`definir_distribuidor_rele`, ou o atributo
  `distribuidor_rele` quando o método não existe). Devolve o
  distribuidor pra montagem acompanhar o `resumo()`.
- Com um distribuidor instalado, o `relay_entrar` do encontro só
  entrega `relay_pareado` DEPOIS de registrar pela guarda, e cada
  lado recebe SÓ a própria prova no campo `prova_rele`: a mensagem
  do criador sai pelo escritor dele (que, com o canal cifrado do
  encontro configurado, é o escritor que lacra — a prova viaja
  dentro do envelope) e a do segundo lado volta na resposta dele.
  A prova de um lado nunca aparece na mensagem do outro.
- Se o registro pela guarda falhar (sessão em uso, por exemplo),
  o pareamento falha fechado: nenhum dos lados recebe
  `relay_pareado` nem prova; os dois recebem `relay_resposta` com
  `rele_prova_indisponivel` e o motivo fica em
  `ultimo_erro_distribuicao` do encontro. O código de uso único já
  foi consumido, como manda a regra do pareamento — nada é
  reemitido em silêncio.
- Sem distribuidor instalado, o encontro segue exatamente como
  antes (pareamento sem prova, pras voltas do relé sem guarda).
- `resumo()` só traz contadores: prova nenhuma sai daqui, nem em
  claro nem inteira. Campo com cara de segredo nunca é aceito como
  identificador de aparelho nesta camada.

Atenção à montagem: com o distribuidor ligado, NÃO use também o
`PareamentoComProvas.entrar` do integrador sobre o mesmo encontro —
ele chamaria `relay_entrar` (que já registra pela guarda) e tentaria
registrar a mesma sessão de novo. O `PareamentoComProvas` segue
útil só pra quem chama `relay_entrar` de um encontro SEM
distribuidor. As voltas guardadas (`ServidorReleTcpGuardado` /
`ServidorReleUdpGuardado`) são as consumidoras das provas
distribuídas aqui.

Prova com dois aparelhos de verdade pela rede fica pra máquina do
prestador. Biblioteca padrão apenas.
"""

from __future__ import annotations

try:  # import como módulo vizinho (uso real, dentro da pasta)
    from vd_servidor_rele_prova import ErroReleProva, GuardaRele
except ImportError:  # pragma: no cover - caminho de teste local
    ErroReleProva = Exception  # type: ignore
    GuardaRele = None  # type: ignore

__all__ = [
    "ErroDistribuicaoRele",
    "DistribuidorProvasRele",
    "ligar",
]


class ErroDistribuicaoRele(Exception):
    """Recusa da distribuição, com o motivo em linguagem simples."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


class DistribuidorProvasRele:
    """Registra o pareamento pela guarda e separa a prova de cada lado.

    `guarda` é uma `GuardaRele` sobre o mesmo núcleo de relé que as
    voltas guardadas usam. O distribuidor é chamável no contrato que
    o `ServidorEncontro` espera de `distribuidor_rele`.
    """

    def __init__(self, guarda):
        if guarda is None:
            raise ErroDistribuicaoRele("guarda_ausente")
        self._guarda = guarda
        self.total_distribuicoes = 0
        self.falhas = 0
        self.ultimo_erro = None

    def distribuir(self, sessao, criador, segundo) -> dict:
        """Registra pela guarda e devolve {aparelho: prova dele}.

        As provas em claro existem só neste retorno, uma vez, pro
        encontro pôr cada uma na mensagem do próprio dono. Erro da
        guarda (ou identificador vazio/igual) sobe sem distribuir
        nada e conta como falha.
        """
        sessao = str(sessao or "").strip()
        criador = str(criador or "").strip()
        segundo = str(segundo or "").strip()
        if not sessao or not criador or not segundo:
            self.falhas += 1
            self.ultimo_erro = "pareamento_incompleto"
            raise ErroDistribuicaoRele("pareamento_incompleto")
        if criador == segundo:
            self.falhas += 1
            self.ultimo_erro = "mesmo_aparelho"
            raise ErroDistribuicaoRele("mesmo_aparelho")
        try:
            provas = self._guarda.registrar(sessao, criador, segundo)
        except Exception as exc:
            self.falhas += 1
            self.ultimo_erro = str(
                getattr(exc, "motivo", None) or exc or "registro_falhou")
            raise
        mapa = {criador: provas.get("lado_a"),
                segundo: provas.get("lado_b")}
        if not all(isinstance(p, str) and p for p in mapa.values()) \
                or mapa[criador] == mapa[segundo]:
            self.falhas += 1
            self.ultimo_erro = "prova_invalida_da_guarda"
            raise ErroDistribuicaoRele("prova_invalida_da_guarda")
        self.total_distribuicoes += 1
        self.ultimo_erro = None
        return mapa

    __call__ = distribuir

    def resumo(self) -> dict:
        """Retrato seguro: só contadores, prova nenhuma."""
        return {"distribuicoes": self.total_distribuicoes,
                "falhas": self.falhas,
                "ultimo_erro": self.ultimo_erro,
                "guarda": self._guarda.resumo()}


def ligar(encontro, guarda) -> DistribuidorProvasRele:
    """Instala a distribuição das provas no servidor de encontro.

    Devolve o distribuidor criado. Encontro sem o método
    `definir_distribuidor_rele` recebe o atributo direto, no mesmo
    nome que o núcleo lê.
    """
    if encontro is None:
        raise ErroDistribuicaoRele("encontro_ausente")
    distribuidor = DistribuidorProvasRele(guarda)
    definir = getattr(encontro, "definir_distribuidor_rele", None)
    if callable(definir):
        definir(distribuidor)
    else:
        encontro.distribuidor_rele = distribuidor
    return distribuidor

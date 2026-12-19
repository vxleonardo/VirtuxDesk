"""Ponte entre o painel do app e o assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk, escrito a partir
da especificação do assistente (ESPEC-RECRIACAO-04, §8 e §10). É a
superfície que a tela dentro da janela da sessão usa pra conversar com
o assistente sem conhecer arquivos nem o controlador por dentro:

- estado em linguagem simples (desligado, incompleto, pronto,
  executando), sempre com a prontidão junto;
- log ao vivo por cursor: a tela pede só as linhas novas desde a
  última leitura, em vez de reler o arquivo inteiro a cada atualização;
- pedido por texto e pedido por voz já transcrito, os dois entrando
  pelo mesmo caminho do controlador; a voz é do prestador, em pt-BR,
  e só entra quando a voz está ligada na configuração;
- parar imediato, delegado ao controlador.

Segurança: nenhum retorno desta ponte traz a chave de API. O estado
vem da visão segura do painel (chave mascarada) e as linhas de log
passam por uma redação defensiva: se a chave aparecer numa linha por
engano de outro módulo, ela sai mascarada daqui.
"""

from __future__ import annotations

from vd_assistente import ControladorAssistente
from vd_assistente_config import ConfigAssistente
from vd_assistente_painel import IDIOMA_VOZ_PADRAO, PainelAssistente


class PontePainelApp:
    """Superfície estável do assistente pra tela do app."""

    def __init__(
        self,
        config: ConfigAssistente | None = None,
        painel: PainelAssistente | None = None,
        controle: ControladorAssistente | None = None,
    ) -> None:
        self.config = config or (painel.config if painel else ConfigAssistente.carregar())
        self.painel = painel or PainelAssistente(self.config)
        # Um controlador só, compartilhado com o painel, pra o estado
        # (rodando, pedido atual) ser o mesmo em todas as leituras.
        self.controle = controle or self.painel._controle

    # ----- redação defensiva ----------------------------------------

    def _redigir(self, texto: str) -> str:
        chave = self.config._ler_chave_api()
        if chave and chave in texto:
            return texto.replace(chave, self.config.chave_api_mascarada())
        return texto

    def _redigir_linhas(self, linhas: list[str]) -> list[str]:
        return [self._redigir(linha) for linha in linhas]

    # ----- estado -----------------------------------------------------

    def estado(self) -> dict:
        """Estado atual em linguagem simples, pronto pra tela mostrar."""
        visao = self.painel.visao()
        rodando = bool(visao["status"]["rodando"])
        if not visao["enabled"]:
            codigo, rotulo = "desligado", "Assistente desligado"
        elif rodando:
            codigo, rotulo = "executando", "Assistente executando"
        elif visao["pronto"]:
            codigo, rotulo = "pronto", "Assistente pronto"
        else:
            codigo, rotulo = "incompleto", "Falta configurar o assistente"
        return {
            "estado": codigo,
            "rotulo": rotulo,
            "rodando": rodando,
            "pedido_atual": visao["status"]["pedido_atual"],
            "pronto": visao["pronto"],
            "prontidao": visao["prontidao"],
            "voz": {
                "ligada": bool(visao["voice_enabled"]),
                "idioma": IDIOMA_VOZ_PADRAO if visao["voice_enabled"] else "",
            },
            "status": visao["status"],
        }

    # ----- log ao vivo por cursor -------------------------------------

    def _todas_linhas(self) -> list[str]:
        # Lê sem limite prático: o cursor trabalha sobre a lista toda.
        return self.controle.ultimas_linhas_log(1_000_000)

    def acompanhar_log(self, cursor: int = 0) -> dict:
        """Linhas novas desde o cursor e o próximo cursor.

        A tela guarda o cursor e chama de novo pra atualizar o log ao
        vivo. Se o arquivo encolheu (troca ou limpeza), o cursor volta
        ao começo e o retorno avisa com ``reiniciado``.
        """
        linhas = self._todas_linhas()
        total = len(linhas)
        try:
            cursor = int(cursor)
        except (TypeError, ValueError):
            cursor = 0
        reiniciado = cursor < 0 or cursor > total
        if reiniciado:
            cursor = 0
        novas = self._redigir_linhas(linhas[cursor:])
        return {
            "linhas": novas,
            "cursor": total,
            "total": total,
            "reiniciado": reiniciado,
        }

    def instantaneo_log(self, quantidade: int = 20) -> dict:
        """Últimas linhas pra primeira pintura da tela, já com cursor."""
        linhas = self._todas_linhas()
        recorte = linhas[-quantidade:] if quantidade > 0 else []
        return {
            "linhas": self._redigir_linhas(recorte),
            "cursor": len(linhas),
            "total": len(linhas),
            "reiniciado": False,
        }

    # ----- pedidos ------------------------------------------------------

    def _enviar(self, pedido: str, origem: str) -> dict:
        antes = len(self._todas_linhas())
        resultado = dict(self.controle.ativar(pedido))
        novas = self.acompanhar_log(antes)
        resultado["origem"] = origem
        resultado["linhas_log"] = novas["linhas"]
        resultado["cursor"] = novas["cursor"]
        resultado["estado"] = self.estado()["estado"]
        return resultado

    def enviar_pedido_texto(self, texto: str) -> dict:
        """Pedido digitado no painel. Entra pelo controlador."""
        return self._enviar((texto or "").strip(), "texto")

    def enviar_pedido_voz(self, transcricao: str, idioma: str = IDIOMA_VOZ_PADRAO) -> dict:
        """Pedido de voz do prestador, já transcrito pelo push-to-talk.

        A transcrição entra como o mesmo pedido de texto, mas só com a
        voz ligada e no idioma pt-BR. Áudio nunca passa por aqui e a
        voz nunca é a do cliente: quem fala é o prestador.
        """
        if not self.config.voice_enabled:
            return {"ok": False, "motivo": "voz desligada", "origem": "voz",
                    "estado": self.estado()["estado"]}
        if (idioma or "").strip() != IDIOMA_VOZ_PADRAO:
            return {"ok": False, "motivo": "idioma da voz deve ser pt-BR",
                    "origem": "voz", "estado": self.estado()["estado"]}
        texto = (transcricao or "").strip()
        if not texto:
            return {"ok": False, "motivo": "transcrição vazia", "origem": "voz",
                    "estado": self.estado()["estado"]}
        return self._enviar(texto, "voz")

    # ----- parada -------------------------------------------------------

    def parar(self) -> dict:
        """Parada imediata pedida pela tela (botão, Esc ou retomada)."""
        resultado = dict(self.controle.parar())
        resultado["estado"] = self.estado()["estado"]
        return resultado


if __name__ == "__main__":
    ponte = PontePainelApp()
    print(ponte.estado())
    print(ponte.instantaneo_log())
    print(ponte.enviar_pedido_texto("abre o navegador e entra no site da Virtux"))
    print(ponte.parar())

"""Limpeza de dados locais do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. Ferramentas de
suporte remoto guardam logs e registros locais da sessão (o limpador de
cache do TeamViewer, por exemplo, apaga logs e cache sem tocar nas
configurações nem no acesso da conta). Aqui o painel de administração
ganha o mesmo cuidado, só que seletivo e com confirmação: o prestador
vê o que existe na própria máquina, escolhe a categoria e apaga só ela.

Regras desta camada:
- tudo mora no diretório de dados do usuário, fora do repo; nada de
  rede e nada de backend;
- `inventario()` só mede: devolve por categoria se existe, quantos
  arquivos e o tamanho total, sem ler conteúdo nenhum (a chave nem
  entra no inventário além de existir ou não);
- categorias: `historico`, `fila`, `logs`, `pacotes` (diagnóstico,
  resumo e prontidão salvos) e `uso` (contagem dos limites; os tetos
  ficam). A configuração comum nunca é apagada por este módulo: as
  preferências do prestador sobrevivem à limpeza;
- a chave de API é categoria própria, `chave`, e separada das outras:
  pedir `chave` junto de outra categoria é recusado, pra ninguém apagar
  a credencial sem querer numa limpeza de rotina;
- `apagar()` exige a confirmação exata "APAGAR"; sem ela, nada sai do
  lugar. Categoria desconhecida também é recusada;
- apagar devolve o relatório do que saiu de verdade (arquivos e bytes),
  pra tela mostrar o resultado sem prometer o que não aconteceu.
"""

from __future__ import annotations

from pathlib import Path

from vd_assistente_config import ConfigAssistente

_CONFIRMACAO = "APAGAR"

_CATEGORIAS = {
    "historico": ("assistente-historico.jsonl",),
    "fila": ("assistente-fila.json",),
    "pacotes": (
        "assistente-diagnostico.json",
        "assistente-resumo.txt",
        "assistente-prontidao.json",
    ),
    "uso": ("assistente-uso.json",),
    "chave": ("assistente-chave.json",),
}


class LimpezaAssistente:
    """Inventário e limpeza seletiva dos dados locais do assistente."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()

    # ----- caminhos ---------------------------------------------------

    @property
    def _diretorio(self) -> Path:
        return self.config._diretorio

    def _arquivos_da(self, categoria: str) -> list[Path]:
        if categoria == "logs":
            return [self._diretorio / self.config.log_file]
        return [self._diretorio / nome for nome in _CATEGORIAS[categoria]]

    def categorias(self) -> list[str]:
        """Categorias que o painel pode oferecer, na ordem de exibição."""
        return ["historico", "fila", "logs", "pacotes", "uso", "chave"]

    # ----- inventário (só mede, nunca lê conteúdo) ---------------------

    def inventario(self) -> dict:
        itens = {}
        total_bytes = 0
        for categoria in self.categorias():
            caminhos = [p for p in self._arquivos_da(categoria) if p.exists()]
            tamanho = 0
            for caminho in caminhos:
                try:
                    tamanho += caminho.stat().st_size
                except OSError:
                    pass
            itens[categoria] = {
                "existe": bool(caminhos),
                "arquivos": len(caminhos),
                "bytes": tamanho,
            }
            total_bytes += tamanho
        return {
            "categorias": itens,
            "total_bytes": total_bytes,
            "tem_chave": itens["chave"]["existe"],
            "config_preservada": True,
        }

    # ----- limpeza ------------------------------------------------------

    def apagar(self, categorias, confirmacao: str = "") -> dict:
        """Apaga só as categorias pedidas. Exige a confirmação exata."""
        if str(confirmacao or "") != _CONFIRMACAO:
            raise ValueError("limpeza precisa da confirmação APAGAR")
        pedidos = list(categorias or [])
        if not pedidos:
            raise ValueError("nenhuma categoria escolhida pra limpar")
        for categoria in pedidos:
            if categoria not in self.categorias():
                raise ValueError("categoria desconhecida: %r" % (categoria,))
        if "chave" in pedidos and len(pedidos) > 1:
            raise ValueError(
                "a chave de API se apaga sozinha, separada das outras categorias")
        apagados = {}
        total_arquivos = 0
        total_bytes = 0
        for categoria in pedidos:
            arquivos = 0
            tamanho = 0
            for caminho in self._arquivos_da(categoria):
                if not caminho.exists():
                    continue
                try:
                    tamanho += caminho.stat().st_size
                    caminho.unlink()
                except OSError:
                    continue
                arquivos += 1
            apagados[categoria] = {"arquivos": arquivos, "bytes": tamanho}
            total_arquivos += arquivos
            total_bytes += tamanho
        return {
            "apagados": apagados,
            "total_arquivos": total_arquivos,
            "total_bytes": total_bytes,
            "config_preservada": True,
        }

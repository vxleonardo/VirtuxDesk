"""Atalhos de pedido do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. Assistentes de
suporte remoto atuais (como o CoPilot do TeamViewer) partem de tarefas
comuns já prontas, tipo abrir o gerenciador de tarefas ou puxar os logs
do sistema, em vez de o prestador digitar o pedido do zero a cada
atendimento. Aqui essas tarefas viram atalhos locais do painel.

Regras desta camada:
- atalho nenhum executa nada: montar só devolve o texto do pedido, que
  segue pelo caminho normal da ponte e do controlador, com confirmação
  quando o atalho marca que precisa;
- os atalhos de fábrica são só de consulta e diagnóstico; atalho que
  mexe na máquina nasce marcado com requer_confirmacao;
- atalho próprio do prestador fica no diretório de dados do usuário,
  fora do repo, e passa pela mesma validação dos de fábrica;
- a chave de API nunca entra: valor de variável que contenha a chave é
  recusado, e nenhum retorno traz a chave.
"""

from __future__ import annotations

import json
import re
from string import Formatter
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO_ATALHOS = "assistente-atalhos.json"
_LIMITE_TITULO = 80
_LIMITE_TEXTO = 500
_LIMITE_VALOR = 120
_LIMITE_PERSONALIZADOS = 50
_ID_VALIDO = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_FORMATADOR = Formatter()

# id, título, texto com {variáveis}, variáveis, requer confirmação
_FABRICA = (
    ("gerenciador-de-tarefas", "Abrir o gerenciador de tarefas",
     "Abre o gerenciador de tarefas e me mostra o que está pesando "
     "na máquina.", (), False),
    ("logs-do-sistema", "Puxar os logs do sistema",
     "Puxa os eventos do sistema dos últimos {dias} dias e resume os "
     "erros mais repetidos.", ("dias",), False),
    ("espaco-em-disco", "Conferir espaço em disco",
     "Confere o espaço livre de cada disco e aponta as pastas que "
     "mais ocupam espaço.", (), False),
    ("programas-na-inicializacao", "Ver programas da inicialização",
     "Lista os programas que abrem junto com o sistema e quanto cada "
     "um atrasa a entrada.", (), False),
    ("rede-basica", "Testar a rede básica",
     "Testa a conexão de rede: endereço, gateway e saída pra "
     "internet, e me diz onde para se falhar.", (), False),
    ("impressoras", "Conferir as impressoras",
     "Lista as impressoras instaladas, a padrão e se alguma está "
     "com a fila travada.", (), False),
    ("reiniciar-servico", "Reiniciar um serviço",
     "Reinicia o serviço {servico} e confirma se ele voltou a rodar.",
     ("servico",), True),
    ("programa-nao-abre", "Programa não abre",
     "O programa {programa} não está abrindo. Confere o que acontece "
     "quando ele tenta abrir e me diz a causa provável.",
     ("programa",), False),
)


def _variaveis_do_texto(texto: str) -> tuple:
    """Nomes das {variáveis} do texto, na ordem em que aparecem."""
    nomes = []
    try:
        partes = list(_FORMATADOR.parse(texto))
    except ValueError:
        raise ValueError("texto com chaves quebradas")
    for _, campo, _, _ in partes:
        if campo is None:
            continue
        if campo not in nomes:
            nomes.append(campo)
    return tuple(nomes)


def _validar_atalho(bruto: dict) -> dict:
    """Valida um atalho e devolve ele limpo. Levanta ValueError."""
    if not isinstance(bruto, dict):
        raise ValueError("atalho precisa ser um objeto")
    id_ = str(bruto.get("id", "")).strip().lower()
    if not _ID_VALIDO.match(id_) or len(id_) > 40:
        raise ValueError(
            "id inválido: %r (use letras minúsculas, números e hífen)"
            % (id_,))
    titulo = str(bruto.get("titulo", "")).strip()
    if not titulo or len(titulo) > _LIMITE_TITULO:
        raise ValueError("título vazio ou longo demais")
    texto = str(bruto.get("texto", "")).strip()
    if not texto or len(texto) > _LIMITE_TEXTO:
        raise ValueError("texto vazio ou longo demais")
    declaradas = _variaveis_do_texto(texto)
    return {
        "id": id_,
        "titulo": titulo,
        "texto": texto,
        "variaveis": list(declaradas),
        "requer_confirmacao": bool(bruto.get("requer_confirmacao",
                                             False)),
        "origem": str(bruto.get("origem", "personalizado")),
    }


class AtalhosAssistente:
    """Catálogo local de pedidos prontos do painel do assistente."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()

    @property
    def caminho(self) -> Path:
        return self.config._diretorio / _ARQUIVO_ATALHOS

    # ----- catálogo -------------------------------------------------

    def _de_fabrica(self) -> list[dict]:
        return [_validar_atalho({
            "id": id_, "titulo": titulo, "texto": texto,
            "requer_confirmacao": confirma, "origem": "fabrica",
        }) for id_, titulo, texto, _, confirma in _FABRICA]

    def _personalizados(self) -> list[dict]:
        if not self.caminho.exists():
            return []
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(dados, list):
            return []
        saida = []
        for bruto in dados:
            try:
                saida.append(_validar_atalho(bruto))
            except ValueError:
                continue
        return saida

    def listar(self) -> list[dict]:
        """Todos os atalhos: fábrica primeiro, personalizados depois."""
        return self._de_fabrica() + self._personalizados()

    def buscar(self, id_: str) -> dict | None:
        id_ = str(id_ or "").strip().lower()
        for atalho in self.listar():
            if atalho["id"] == id_:
                return atalho
        return None

    # ----- personalizados (arquivo local, fora do repo) -------------

    def _salvar_personalizados(self, lista: list[dict]) -> None:
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        bruto = [{"id": a["id"], "titulo": a["titulo"],
                  "texto": a["texto"],
                  "requer_confirmacao": a["requer_confirmacao"]}
                 for a in lista]
        self.caminho.write_text(
            json.dumps(bruto, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    def adicionar(self, id_: str, titulo: str, texto: str,
                  requer_confirmacao: bool = False) -> dict:
        """Cria um atalho próprio. Id repetido é recusado."""
        atalho = _validar_atalho({
            "id": id_, "titulo": titulo, "texto": texto,
            "requer_confirmacao": requer_confirmacao,
            "origem": "personalizado"})
        if self.buscar(atalho["id"]) is not None:
            raise ValueError("já existe atalho com esse id: %r"
                             % (atalho["id"],))
        atuais = self._personalizados()
        if len(atuais) >= _LIMITE_PERSONALIZADOS:
            raise ValueError("limite de atalhos próprios atingido")
        atuais.append(atalho)
        self._salvar_personalizados(atuais)
        return dict(atalho)

    def remover(self, id_: str) -> bool:
        """Remove um atalho próprio. De fábrica não sai; devolve se saiu."""
        id_ = str(id_ or "").strip().lower()
        atuais = self._personalizados()
        novos = [a for a in atuais if a["id"] != id_]
        if len(novos) == len(atuais):
            return False
        self._salvar_personalizados(novos)
        return True

    # ----- montar o pedido (não executa nada) ------------------------

    def montar(self, id_: str, valores: dict | None = None) -> dict:
        """Monta o texto do pedido do atalho, sem executar.

        O texto montado segue pelo caminho normal da ponte e do
        controlador. Variável faltando, valor desconhecido ou valor
        com a chave de API são recusados com motivo simples.
        """
        atalho = self.buscar(id_)
        if atalho is None:
            raise ValueError("atalho não encontrado: %r" % (id_,))
        valores = dict(valores or {})
        esperadas = list(atalho["variaveis"])
        for nome in valores:
            if nome not in esperadas:
                raise ValueError("valor que o atalho não usa: %r"
                                 % (nome,))
        chave = self.config._ler_chave_api()
        limpos = {}
        for nome in esperadas:
            valor = str(valores.get(nome, "")).strip()
            if not valor:
                raise ValueError("falta o valor de: %s" % (nome,))
            if len(valor) > _LIMITE_VALOR:
                raise ValueError("valor longo demais em: %s" % (nome,))
            if "{" in valor or "}" in valor:
                raise ValueError("valor com chaves em: %s" % (nome,))
            if chave and chave in valor:
                raise ValueError(
                    "valor de %s contém a chave de API; recusado"
                    % (nome,))
            limpos[nome] = valor
        pedido = atalho["texto"].format(**limpos)
        return {
            "atalho": atalho["id"],
            "titulo": atalho["titulo"],
            "pedido": pedido,
            "requer_confirmacao": atalho["requer_confirmacao"],
            "origem": atalho["origem"],
        }

# Virtux Desk - recriacao do assistente: desfazer acoes (original)
# Guias de rollback de agentes de IA (Basis, "undo button" com
# compensador verificado, nov/2026; Cynked, "AI Agent Rollback &
# Recovery Playbook", 2026) batem na mesma tecla: toda acao que muda
# estado precisa ser classificada antes de executar como reversivel,
# condicionalmente reversivel ou irreversivel; o passo que desfaz
# (a compensacao) e registrado ANTES da acao, nunca depois; e o
# rollback roda os passos em ordem inversa, recusando o que nao tem
# compensacao registrada. Acao sem classificacao falha fechada.
# Pro assistente do prestador isso vira politica local: pilha de
# desfazer por sessao guardada no diretorio de dados do usuario,
# fora do repo. O modulo so registra, classifica e devolve o passo
# de desfazer pro painel executar pelo caminho normal com a
# confirmacao do prestador: ele nunca executa nada sozinho, nunca
# le a chave de API e nunca chama o provedor.
from __future__ import annotations
import json, re, time
from pathlib import Path

_ARQUIVO = "assistente-desfazer.json"
REVERSIBILIDADES = ("reversivel", "condicional", "irreversivel")
_TETO_POR_SESSAO = 50
_TETO_DESCRICAO = 300
_TETO_PASSO = 500
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")

def _parece_segredo(t):
    return isinstance(t, str) and bool(_SEGREDO_RE.search(t))

def _texto(valor, campo, teto):
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{campo} precisa ser texto nao vazio")
    valor = valor.strip()
    if _parece_segredo(valor):
        raise ValueError(f"{campo} com cara de segredo recusado")
    if len(valor) > teto:
        raise ValueError(f"{campo} passa do teto de {teto} caracteres")
    return valor

class DesfazerAssistente:
    """Pilha local de desfazer das acoes do assistente, por sessao."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._itens = []  # lista de dicts, ordem de registro
        self._carregar()

    def _carregar(self):
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO):
            return
        itens = bruto.get("itens")
        if not isinstance(itens, list):
            return
        for it in itens:
            if not isinstance(it, dict):
                continue
            if any(k in it for k in _CAMPOS_SEGREDO):
                continue
            sessao = it.get("sessao"); descricao = it.get("descricao")
            rev = it.get("reversibilidade"); passo = it.get("passo_desfazer")
            estado = it.get("estado")
            if (isinstance(sessao, str) and sessao and isinstance(descricao, str)
                    and descricao and not _parece_segredo(descricao)
                    and rev in REVERSIBILIDADES and estado in ("pendente", "desfeita")
                    and (passo is None or (isinstance(passo, str) and not _parece_segredo(passo)))):
                self._itens.append({"sessao": sessao, "descricao": descricao,
                                    "reversibilidade": rev, "passo_desfazer": passo,
                                    "estado": estado,
                                    "registrado_em": it.get("registrado_em")})

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"itens": self._itens},
            ensure_ascii=False, indent=2), encoding="utf-8")

    def _pendentes(self, sessao):
        return [i for i in self._itens
                if i["sessao"] == sessao and i["estado"] == "pendente"]

    def registrar(self, sessao, descricao, reversibilidade, passo_desfazer=None):
        sessao = _texto(sessao, "sessao", 120)
        descricao = _texto(descricao, "descricao", _TETO_DESCRICAO)
        if reversibilidade not in REVERSIBILIDADES:
            raise ValueError("reversibilidade desconhecida: use reversivel, condicional ou irreversivel")
        if reversibilidade == "irreversivel":
            if passo_desfazer is not None:
                raise ValueError("acao irreversivel nao tem passo de desfazer")
            passo = None
        else:
            if passo_desfazer is None:
                raise ValueError("acao reversivel ou condicional exige o passo de desfazer registrado antes de agir")
            passo = _texto(passo_desfazer, "passo de desfazer", _TETO_PASSO)
        if len(self._pendentes(sessao)) >= _TETO_POR_SESSAO:
            raise ValueError(f"sessao ja tem {_TETO_POR_SESSAO} acoes pendentes de desfazer")
        item = {"sessao": sessao, "descricao": descricao,
                "reversibilidade": reversibilidade, "passo_desfazer": passo,
                "estado": "pendente", "registrado_em": self._agora()}
        self._itens.append(item)
        self._salvar()
        return dict(item)

    def pode_desfazer(self, sessao):
        pend = self._pendentes(sessao)
        if not pend:
            return {"pode": False, "motivo": "nada pendente nesta sessao"}
        topo = pend[-1]
        if topo["reversibilidade"] == "irreversivel":
            return {"pode": False,
                    "motivo": "ultima acao e irreversivel: nao da pra desfazer",
                    "descricao": topo["descricao"]}
        return {"pode": True, "motivo": "ok", "descricao": topo["descricao"],
                "passo_desfazer": topo["passo_desfazer"],
                "condicional": topo["reversibilidade"] == "condicional"}

    def desfazer_ultima(self, sessao):
        """Devolve o passo da ultima acao desfazivel e marca como desfeita.

        Nao executa o passo: quem executa e o painel, pelo caminho
        normal, com a confirmacao do prestador.
        """
        consulta = self.pode_desfazer(sessao)
        if not consulta["pode"]:
            raise ValueError(consulta["motivo"])
        topo = self._pendentes(sessao)[-1]
        topo["estado"] = "desfeita"
        self._salvar()
        return {"descricao": topo["descricao"],
                "passo_desfazer": topo["passo_desfazer"],
                "condicional": topo["reversibilidade"] == "condicional"}

    def desfazer_tudo(self, sessao):
        """Devolve os passos em ordem inversa; para no irreversivel."""
        passos = []
        while True:
            consulta = self.pode_desfazer(sessao)
            if not consulta["pode"]:
                break
            passos.append(self.desfazer_ultima(sessao))
        restantes = len(self._pendentes(sessao))
        return {"passos": passos, "restantes_pendentes": restantes,
                "parou_em_irreversivel": restantes > 0}

    def encerrar_sessao(self, sessao):
        antes = len(self._pendentes(sessao))
        self._itens = [i for i in self._itens
                       if not (i["sessao"] == sessao and i["estado"] == "pendente")]
        self._salvar()
        return {"descartadas": antes}

    def estado(self, sessao=None):
        itens = self._itens if sessao is None else [i for i in self._itens if i["sessao"] == sessao]
        pend = [i for i in itens if i["estado"] == "pendente"]
        return {"pendentes": len(pend),
                "desfeitas": sum(1 for i in itens if i["estado"] == "desfeita"),
                "irreversiveis_pendentes": sum(1 for i in pend if i["reversibilidade"] == "irreversivel"),
                "ultima": pend[-1]["descricao"] if pend else None,
                "pode_desfazer": bool(pend) and pend[-1]["reversibilidade"] != "irreversivel"}

    def texto_simples(self, sessao=None):
        e = self.estado(sessao)
        if e["pendentes"] == 0:
            return "Nada pra desfazer: nenhuma acao pendente registrada."
        base = f"{e['pendentes']} acao(oes) pendente(s) de desfazer"
        if e["irreversiveis_pendentes"]:
            base += f", {e['irreversiveis_pendentes']} irreversivel(is)"
        if e["pode_desfazer"]:
            base += f". Ultima: {e['ultima']}."
        else:
            base += ". A ultima e irreversivel, nao da pra desfazer."
        return base

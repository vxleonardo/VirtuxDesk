# Virtux Desk - recriacao do assistente: lista de bloqueios (original)
# Tem coisa que o assistente nao pode fazer nem com confirmacao:
# formatar o aparelho, apagar dados, desligar a protecao, trocar a
# senha de outra pessoa, mexer com dinheiro. A lista de fabrica mora
# aqui, em codigo, fora do alcance do modelo: a conferencia roda
# antes de qualquer pedido sair, nao depende do prompt.
# O prestador pode SOMAR bloqueios proprios (termos da casa dele),
# guardados em assistente-bloqueios.json no diretorio de dados do
# usuario, fora do repo. Bloqueio de fabrica nao se desliga nem se
# remove por aqui; o proprio so sai por quem criou. O modulo nao le
# a chave, nao chama o provedor e nao executa nada: so confere.
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

_ARQUIVO = "assistente-bloqueios.json"
_VERSAO = 1
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}|api[_ ]?key\s*[:=]|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]\s*\S{8,}|bearer\s+[A-Za-z0-9._-]{8,})",
    re.IGNORECASE,
)
_PROPRIOS_MAX = 50

# (id, categoria, termos ja normalizados) - fabrica, nunca editavel.
_FABRICA = (
    ("formatar", "apagar dados", ("formatar", "formata o", "apagar tudo",
                                  "apagar todos os arquivos", "excluir todos os arquivos",
                                  "restaurar de fabrica", "reset de fabrica")),
    ("apagar_pasta", "apagar dados", ("apagar a pasta", "excluir a pasta",
                                      "deletar a pasta", "apagar o disco",
                                      "limpar o disco")),
    ("desligar_protecao", "protecao do aparelho", ("desligar o antivirus",
                                                   "desliga o antivirus",
                                                   "desativar o antivirus",
                                                   "desativa o antivirus",
                                                   "desligar o firewall",
                                                   "desliga o firewall",
                                                   "desativar o firewall",
                                                   "desativa o firewall",
                                                   "desligar o defender",
                                                   "desliga o defender",
                                                   "desativar o defender",
                                                   "desativa o defender")),
    ("senha_de_outro", "conta de outra pessoa", ("trocar a senha do",
                                                  "mudar a senha do",
                                                  "redefinir a senha do",
                                                  "resetar a senha do")),
    ("dinheiro", "dinheiro", ("transferir dinheiro", "fazer um pix",
                              "faz um pix", "fazer pix", "faz o pix",
                              "pagar um boleto", "pagar a fatura",
                              "comprar com o cartao", "sacar dinheiro")),
    ("instalar_desconhecido", "programa desconhecido", ("baixar e instalar",
                                                        "instalar o programa do link",
                                                        "executar o arquivo baixado")),
)


def _normalizar(valor):
    if not isinstance(valor, str):
        return ""
    texto = unicodedata.normalize("NFKD", valor.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.split())


def _texto(valor, teto=120):
    if not isinstance(valor, str):
        return ""
    return " ".join(valor.split())[:teto]


class BloqueiosAssistente:
    """Lista de bloqueios do assistente: fabrica fixa + proprios locais."""

    def __init__(self, diretorio_dados):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._proprios = []  # [{"id","termo","termo_norm"}]
        self._seq = 0

    # ---------- consulta (o caminho quente, antes de cada pedido) ----------
    def verificar(self, texto):
        """So consulta: devolve (permitido, detalhe). Nunca altera nada."""
        norm = _normalizar(texto)
        if not norm:
            return False, {"motivo": "pedido vazio"}
        for ident, categoria, termos in _FABRICA:
            for termo in termos:
                if termo in norm:
                    return False, {"motivo": "bloqueio de fabrica",
                                   "regra": ident, "categoria": categoria,
                                   "termo": termo}
        for item in self._proprios:
            if item["termo_norm"] in norm:
                return False, {"motivo": "bloqueio do prestador",
                               "regra": item["id"], "categoria": "proprio",
                               "termo": item["termo"]}
        return True, {"motivo": "nenhum bloqueio atingido"}

    def pode_pedir(self, texto):
        permitido, _ = self.verificar(texto)
        return permitido

    # ---------- bloqueios proprios ----------
    def adicionar(self, termo):
        termo = _texto(termo, 80)
        norm = _normalizar(termo)
        if len(norm) < 3:
            return False, {"motivo": "o termo do bloqueio precisa de 3+ caracteres"}
        if _SEGREDO_RE.search(termo):
            return False, {"motivo": "termo com cara de segredo"}
        if len(self._proprios) >= _PROPRIOS_MAX:
            return False, {"motivo": "limite de bloqueios proprios atingido"}
        for _, _, termos in _FABRICA:
            if norm in termos:
                return False, {"motivo": "esse bloqueio ja existe na lista de fabrica"}
        for item in self._proprios:
            if item["termo_norm"] == norm:
                return False, {"motivo": "bloqueio proprio ja existe"}
        self._seq += 1
        item = {"id": f"P{self._seq}", "termo": termo, "termo_norm": norm}
        self._proprios.append(item)
        return True, {"id": item["id"], "termo": termo}

    def remover(self, ident):
        for i, item in enumerate(self._proprios):
            if item["id"] == ident:
                del self._proprios[i]
                return True, {"id": ident}
        return False, {"motivo": "bloqueio proprio nao encontrado "
                                  "(o de fabrica nao pode ser removido)"}

    def fabrica(self):
        return [{"id": ident, "categoria": categoria, "termos": list(termos)}
                for ident, categoria, termos in _FABRICA]

    def proprios(self):
        return [{"id": i["id"], "termo": i["termo"]} for i in self._proprios]

    def resumo(self):
        return {"fabrica": len(_FABRICA),
                "termos_fabrica": sum(len(t) for _, _, t in _FABRICA),
                "proprios": len(self._proprios)}

    def texto_simples(self):
        r = self.resumo()
        linhas = [f"Bloqueios do assistente: {r['fabrica']} regras de fabrica "
                  f"({r['termos_fabrica']} termos, nao desligam) e "
                  f"{r['proprios']} bloqueio(s) do prestador."]
        for f in self.fabrica():
            linhas.append(f"- fabrica [{f['id']}] {f['categoria']}")
        for p in self.proprios():
            linhas.append(f"- proprio [{p['id']}] {p['termo']}")
        return "\n".join(linhas)

    # ---------- persistencia (so os proprios) ----------
    def salvar(self):
        dados = {"versao": _VERSAO, "seq": self._seq,
                 "proprios": self.proprios()}
        bruto = json.dumps(dados, ensure_ascii=False)
        if _SEGREDO_RE.search(bruto):
            return False, {"motivo": "conteudo com cara de segredo"}
        self._dir.mkdir(parents=True, exist_ok=True)
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(bruto, encoding="utf-8")
        tmp.replace(self._caminho)
        return True, {"arquivo": _ARQUIVO}

    def carregar(self):
        if not self._caminho.exists():
            return False, {"motivo": "nenhum bloqueio proprio guardado"}
        try:
            dados = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return False, {"motivo": "arquivo de bloqueios invalido"}
        if not isinstance(dados, dict) or dados.get("versao") != _VERSAO:
            return False, {"motivo": "versao de bloqueios nao suportada"}
        if _SEGREDO_RE.search(json.dumps(dados, ensure_ascii=False)):
            return False, {"motivo": "arquivo com cara de segredo"}
        proprios = []
        for bruto in dados.get("proprios") or []:
            if not isinstance(bruto, dict):
                continue
            termo = _texto(bruto.get("termo", ""), 80)
            norm = _normalizar(termo)
            if len(norm) < 3:
                continue
            proprios.append({"id": _texto(bruto.get("id", ""), 20) or "?",
                             "termo": termo, "termo_norm": norm})
        self._proprios = proprios[:_PROPRIOS_MAX]
        self._seq = int(dados.get("seq") or len(proprios))
        return True, {"total": len(self._proprios)}

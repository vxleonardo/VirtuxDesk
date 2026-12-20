# Virtux Desk - recriacao do assistente: plano aprovado antes de executar (original)
# Guias atuais de agentes com humano no circuito (human-in-the-loop)
# distinguem aprovar cada acao de aprovar o PLANO inteiro: o assistente
# escreve os passos que pretende fazer, o prestador revisa, edita ou
# recusa, e so depois o plano roda, passo a passo na ordem. A aprovacao
# vale pro texto exato dos passos: editar, remover ou reordenar qualquer
# passo depois de aprovado desfaz a aprovacao e o plano volta pra
# revisao. O estado fica no diretorio de dados do usuario, fora do
# repositorio, e o modulo nunca le a chave nem executa passo nenhum:
# quem executa e o painel pelo caminho normal, marcando cada passo.
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-plano.json"
_TETO_PASSOS = 20
_PASSO_MIN, _PASSO_MAX = 3, 300
_TITULO_MIN, _TITULO_MAX = 3, 120
_MOTIVO_MAX = 300
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)
_CAMPOS_SEGREDO = ("chave", "senha", "token", "segredo", "api_key", "apikey")


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _tem_campo_segredo(obj) -> bool:
    if isinstance(obj, dict):
        for chave, valor in obj.items():
            nome = str(chave).lower()
            if any(c in nome for c in _CAMPOS_SEGREDO):
                return True
            if _tem_campo_segredo(valor):
                return True
    elif isinstance(obj, list):
        return any(_tem_campo_segredo(item) for item in obj)
    return False


def _texto_valido(texto, minimo, maximo) -> bool:
    return (isinstance(texto, str) and minimo <= len(texto.strip()) <= maximo
            and not _parece_segredo(texto))


class PlanoAssistente:
    """Plano de passos do assistente aprovado pelo prestador antes de rodar."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._sessao = ""
        self._titulo = ""
        self._passos = []  # [{"texto": str, "sensivel": bool, "estado": str}]
        self._situacao = "vazio"  # vazio|rascunho|aguardando|aprovado|recusado|executando|concluido|falhou
        self._motivo_recusa = ""
        self._impressao_aprovada = ""
        self._totais = {"planos": 0, "aprovados": 0, "recusados": 0,
                        "concluidos": 0, "falhas": 0, "passos_feitos": 0}
        self._carregar()

    # ---------- persistencia ----------

    def _carregar(self):
        try:
            bruto = self._caminho.read_text(encoding="utf-8")
            dados = json.loads(bruto)
        except Exception:
            return
        if not isinstance(dados, dict) or _tem_campo_segredo(dados):
            return
        try:
            self._sessao = str(dados.get("sessao", ""))[:64]
            self._titulo = str(dados.get("titulo", ""))[:_TITULO_MAX]
            passos = dados.get("passos", [])
            if isinstance(passos, list):
                for item in passos[:_TETO_PASSOS]:
                    if (isinstance(item, dict)
                            and _texto_valido(item.get("texto"), _PASSO_MIN, _PASSO_MAX)
                            and item.get("estado") in ("pendente", "feito", "falhou", "pulado")):
                        self._passos.append({
                            "texto": item["texto"].strip(),
                            "sensivel": bool(item.get("sensivel", False)),
                            "estado": item["estado"],
                        })
            situacao = dados.get("situacao")
            if situacao in ("rascunho", "aguardando", "aprovado", "recusado",
                            "executando", "concluido", "falhou"):
                self._situacao = situacao
            else:
                self._situacao = "rascunho" if self._passos else "vazio"
            self._motivo_recusa = str(dados.get("motivo_recusa", ""))[:_MOTIVO_MAX]
            self._impressao_aprovada = str(dados.get("impressao_aprovada", ""))
            totais = dados.get("totais", {})
            if isinstance(totais, dict):
                for chave in self._totais:
                    valor = totais.get(chave)
                    if isinstance(valor, int) and valor >= 0:
                        self._totais[chave] = valor
        except Exception:
            self._passos = []
            self._situacao = "vazio"

    def _salvar(self):
        dados = {
            "_versao": 1,
            "sessao": self._sessao,
            "titulo": self._titulo,
            "passos": self._passos,
            "situacao": self._situacao,
            "motivo_recusa": self._motivo_recusa,
            "impressao_aprovada": self._impressao_aprovada,
            "totais": self._totais,
        }
        if _tem_campo_segredo(dados):
            raise ValueError("segredo recusado")
        self._dir.mkdir(parents=True, exist_ok=True)
        temporario = self._caminho.with_suffix(".tmp")
        temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=1),
                              encoding="utf-8")
        os.chmod(temporario, 0o600)
        temporario.replace(self._caminho)

    # ---------- impressao do plano (aprovacao amarrada ao texto) ----------

    def _impressao(self) -> str:
        linhas = [self._titulo] + [
            ("1|" if p["sensivel"] else "0|") + p["texto"] for p in self._passos]
        return hashlib.sha256("\n".join(linhas).encode("utf-8")).hexdigest()

    def _desfaz_aprovacao_se_mudou(self):
        if self._situacao in ("aprovado", "executando"):
            if self._impressao() != self._impressao_aprovada:
                self._situacao = "aguardando"
                self._impressao_aprovada = ""
                for passo in self._passos:
                    passo["estado"] = "pendente"

    # ---------- montagem do plano ----------

    def novo_plano(self, sessao, titulo, passos):
        if not _texto_valido(sessao, 1, 64):
            raise ValueError("sessao invalida")
        if not _texto_valido(titulo, _TITULO_MIN, _TITULO_MAX):
            raise ValueError("titulo invalido")
        if not isinstance(passos, list) or not 1 <= len(passos) <= _TETO_PASSOS:
            raise ValueError("plano precisa de 1 a %d passos" % _TETO_PASSOS)
        limpos = []
        for item in passos:
            if isinstance(item, str):
                texto, sensivel = item, False
            elif isinstance(item, dict):
                texto, sensivel = item.get("texto"), bool(item.get("sensivel", False))
            else:
                raise ValueError("passo invalido")
            if not _texto_valido(texto, _PASSO_MIN, _PASSO_MAX):
                raise ValueError("passo invalido")
            limpos.append({"texto": texto.strip(), "sensivel": sensivel,
                           "estado": "pendente"})
        self._sessao = sessao.strip()
        self._titulo = titulo.strip()
        self._passos = limpos
        self._situacao = "rascunho"
        self._motivo_recusa = ""
        self._impressao_aprovada = ""
        self._totais["planos"] += 1
        self._salvar()
        return self.estado()

    def _exigir_editavel(self):
        if self._situacao not in ("rascunho", "aguardando", "aprovado", "executando"):
            raise ValueError("plano nao editavel nesta situacao")

    def editar_passo(self, indice, texto):
        self._exigir_editavel()
        if not isinstance(indice, int) or not 0 <= indice < len(self._passos):
            raise ValueError("passo fora do plano")
        if not _texto_valido(texto, _PASSO_MIN, _PASSO_MAX):
            raise ValueError("passo invalido")
        self._passos[indice]["texto"] = texto.strip()
        self._desfaz_aprovacao_se_mudou()
        if self._situacao == "aprovado":
            self._situacao = "aguardando"
            self._impressao_aprovada = ""
        self._salvar()
        return self.estado()

    def remover_passo(self, indice):
        self._exigir_editavel()
        if not isinstance(indice, int) or not 0 <= indice < len(self._passos):
            raise ValueError("passo fora do plano")
        if len(self._passos) <= 1:
            raise ValueError("plano nao pode ficar sem passos")
        del self._passos[indice]
        if self._situacao == "aprovado":
            self._situacao = "aguardando"
            self._impressao_aprovada = ""
        self._desfaz_aprovacao_se_mudou()
        self._salvar()
        return self.estado()

    # ---------- aprovacao ----------

    def enviar_para_aprovacao(self):
        if self._situacao != "rascunho":
            raise ValueError("so rascunho vai pra aprovacao")
        self._situacao = "aguardando"
        self._salvar()
        return self.estado()

    def aprovar(self):
        if self._situacao != "aguardando":
            raise ValueError("plano nao esta aguardando aprovacao")
        self._situacao = "aprovado"
        self._impressao_aprovada = self._impressao()
        self._motivo_recusa = ""
        self._totais["aprovados"] += 1
        self._salvar()
        return self.estado()

    def recusar(self, motivo=""):
        if self._situacao not in ("rascunho", "aguardando", "aprovado"):
            raise ValueError("plano nao pode ser recusado nesta situacao")
        if motivo and not _texto_valido(motivo, 1, _MOTIVO_MAX):
            raise ValueError("motivo invalido")
        self._situacao = "recusado"
        self._motivo_recusa = motivo.strip() if motivo else ""
        self._impressao_aprovada = ""
        self._totais["recusados"] += 1
        self._salvar()
        return self.estado()

    # ---------- execucao acompanhada (quem executa e o painel) ----------

    def pode_executar(self) -> bool:
        return (self._situacao in ("aprovado", "executando")
                and self._impressao() == self._impressao_aprovada
                and any(p["estado"] == "pendente" for p in self._passos))

    def proximo_passo(self):
        if not self.pode_executar():
            return None
        for indice, passo in enumerate(self._passos):
            if passo["estado"] == "pendente":
                return {"indice": indice, "texto": passo["texto"],
                        "sensivel": passo["sensivel"]}
        return None

    def concluir_passo(self, indice):
        if self._situacao not in ("aprovado", "executando"):
            raise ValueError("plano nao esta em execucao")
        if self._impressao() != self._impressao_aprovada:
            self._desfaz_aprovacao_se_mudou()
            self._salvar()
            raise ValueError("plano mudou depois da aprovacao")
        esperado = self.proximo_passo()
        if esperado is None or esperado["indice"] != indice:
            raise ValueError("passos so concluem na ordem")
        if self._situacao == "aprovado":
            self._situacao = "executando"
        self._passos[indice]["estado"] = "feito"
        self._totais["passos_feitos"] += 1
        if all(p["estado"] != "pendente" for p in self._passos):
            self._situacao = "concluido"
            self._totais["concluidos"] += 1
        self._salvar()
        return self.estado()

    def falhar_passo(self, indice, motivo=""):
        if self._situacao not in ("aprovado", "executando"):
            raise ValueError("plano nao esta em execucao")
        esperado = self.proximo_passo()
        if esperado is None or esperado["indice"] != indice:
            raise ValueError("so o passo atual pode falhar")
        if motivo and not _texto_valido(motivo, 1, _MOTIVO_MAX):
            raise ValueError("motivo invalido")
        self._passos[indice]["estado"] = "falhou"
        self._situacao = "falhou"
        self._motivo_recusa = motivo.strip() if motivo else ""
        self._totais["falhas"] += 1
        self._salvar()
        return self.estado()

    def encerrar_sessao(self, sessao=None):
        if sessao is not None and sessao != self._sessao:
            return self.estado()
        if self._situacao in ("rascunho", "aguardando", "aprovado", "executando"):
            self._situacao = "vazio"
            self._passos = []
            self._titulo = ""
            self._sessao = ""
            self._impressao_aprovada = ""
            self._salvar()
        return self.estado()

    # ---------- visoes ----------

    def estado(self):
        feitos = sum(1 for p in self._passos if p["estado"] == "feito")
        return {
            "situacao": self._situacao,
            "sessao": self._sessao,
            "titulo": self._titulo,
            "passos": [dict(p) for p in self._passos],
            "progresso": {"feitos": feitos, "total": len(self._passos)},
            "pode_executar": self.pode_executar(),
            "motivo_recusa": self._motivo_recusa,
            "totais": dict(self._totais),
        }

    def texto_simples(self):
        e = self.estado()
        linhas = ["Plano do assistente: %s" % (e["titulo"] or "nenhum")]
        linhas.append("Situacao: %s" % e["situacao"])
        for i, passo in enumerate(e["passos"]):
            marca = {"pendente": "[ ]", "feito": "[x]", "falhou": "[!]",
                     "pulado": "[-]"}[passo["estado"]]
            linhas.append("%s %d. %s%s" % (
                marca, i + 1, passo["texto"],
                " (sensivel)" if passo["sensivel"] else ""))
        linhas.append("Progresso: %d de %d passos" % (
            e["progresso"]["feitos"], e["progresso"]["total"]))
        if e["motivo_recusa"]:
            linhas.append("Motivo: %s" % e["motivo_recusa"])
        return "\n".join(linhas)

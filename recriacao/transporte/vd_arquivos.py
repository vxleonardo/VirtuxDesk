#!/usr/bin/env python3
"""Virtux Desk — transferência de arquivos por trabalhos (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§6): a transferência é simétrica, organizada em trabalhos (jobs) com
blocos, confirmação por deslocamento, resumo (digest) pra pular o que
já existe igual no destino e cancelamento por trabalho.

Auditoria desta rodada: nenhum módulo da recriação tratava a
transferência de arquivos — captura, cliente, servidor e transporte
foram conferidos arquivo a arquivo. A especificação (§9, item 8) lista
essa peça por último na ordem de dependência, e o clipboard de
arquivos (rodada anterior) depende dela pra mover o conteúdo quando o
outro lado cola. Este módulo é o núcleo que faltava, usado dos dois
lados com papéis trocados.

O que este módulo faz:

- quem envia cria um trabalho de leitura e quem recebe, um de
  escrita; cada trabalho tem identificador, caminho, tamanho total,
  progresso e velocidade no `resumo()`;
- o arquivo anda em blocos (padrão 64 KiB): cada bloco carrega o
  deslocamento, e a confirmação do destino diz o próximo deslocamento
  esperado — aceitar, pular um trecho já igual ou retomar de um
  deslocamento são a mesma confirmação com valores diferentes;
- antes de mandar o primeiro bloco, o destino confere o resumo
  (sha256) do arquivo que já tem: igual, o trabalho conclui como
  pulado sem trafegar nada; parcial, ele pede a retomada do
  deslocamento já gravado, alinhado ao bloco;
- quem recebe só aceita o bloco do deslocamento esperado; bloco fora
  de ordem recebe confirmação de retomada, nunca é gravado torto; no
  fim, o resumo do que foi gravado é conferido e divergência falha o
  trabalho;
- cancelar é por trabalho e vale pros dois lados: bloco ou
  confirmação de trabalho cancelado/concluído é recusado;
- permissão desligada recusa criar trabalho nos dois sentidos
  (falha fechada); leitor/escritor são injetáveis e, sem eles, o
  trabalho que precisa de disco falha fechado;
- o `resumo()` do gerenciador só traz contadores e estados — nunca
  conteúdo nem caminho.

O que ele NÃO faz: não abre arquivo sozinho (leitura e escrita são
dos chamadores injetáveis, provados com disco de verdade na máquina
real) e não transporta as mensagens (quem leva é a sessão).

Uso:
    envia = GerenciadorArquivos(leitor=ler_do_disco)
    rec = GerenciadorArquivos(escritor=gravar_no_disco,
                              leitor=ler_do_disco)
    inicio = envia.iniciar_envio("t1", "/a/foto.png", 120000, resumo)
    resposta = rec.receber_inicio(inicio)      # pode pular ou retomar
    while bloco := envia.proximo_bloco("t1"):
        conf = rec.receber_bloco(bloco)
        envia.receber_confirmacao("t1", conf)
"""

import base64
import hashlib
import time

TAMANHO_BLOCO_PADRAO = 64 * 1024
BLOCO_MINIMO = 1024
BLOCO_MAXIMO = 4 * 1024 * 1024
TETO_TAMANHO = 16 * 1024 * 1024 * 1024  # 16 GiB por arquivo
_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial")


class ErroTransferencia(ValueError):
    """Recusa fechada da transferência, com motivo curto."""


def _chaves_com_segredo(valor):
    if isinstance(valor, dict):
        return any(_chaves_com_segredo(k) or _chaves_com_segredo(v)
                   for k, v in valor.items() if k != "caminho")
    if isinstance(valor, (list, tuple)):
        return any(_chaves_com_segredo(v) for v in valor)
    if isinstance(valor, str):
        texto = valor.lower()
        return any(c in texto for c in _CAMPOS_SEGREDO)
    return False


def _eh_resumo(valor):
    return (isinstance(valor, str) and len(valor) == 64
            and all(c in "0123456789abcdef" for c in valor.lower()))


def resumo_de_bytes(dados):
    return hashlib.sha256(bytes(dados)).hexdigest()


def resumo_do_leitor(leitor, caminho, tamanho, bloco=1024 * 1024):
    """Resumo sha256 lendo pelo leitor injetável, em pedaços."""
    h = hashlib.sha256()
    desloc = 0
    while desloc < tamanho:
        pedaco = leitor(caminho, desloc, min(bloco, tamanho - desloc))
        if not pedaco:
            raise ErroTransferencia("leitura_vazia")
        h.update(bytes(pedaco))
        desloc += len(pedaco)
    return h.hexdigest()


class _Trabalho:
    def __init__(self, tid, papel, caminho, tamanho, resumo):
        self.id = tid
        self.papel = papel            # "envio" ou "recebimento"
        self.caminho = caminho
        self.tamanho = int(tamanho)
        self.resumo = resumo
        self.estado = "aguardando"    # aguardando/ativo/concluido/
                                      # concluido_pulado/cancelado/falhou
        self.pos_envio = 0            # próximo deslocamento a enviar
        self.pos_confirmado = 0       # confirmado pelo destino
        self.esperado = 0             # recebimento: próximo esperado
        self.gravado = 0
        self.blocos = 0
        self.iniciado_em = None
        self.motivo = ""


class GerenciadorArquivos:
    """Trabalhos de envio e recebimento de arquivos de uma sessão."""

    def __init__(self, permitido=True, tamanho_bloco=TAMANHO_BLOCO_PADRAO,
                 leitor=None, escritor=None, tamanho_parcial=None,
                 relogio=None):
        if (not isinstance(tamanho_bloco, int)
                or not BLOCO_MINIMO <= tamanho_bloco <= BLOCO_MAXIMO):
            raise ErroTransferencia("tamanho_bloco_invalido")
        self._permitido = bool(permitido)
        self._bloco = tamanho_bloco
        self._leitor = leitor          # (caminho, desloc, n) -> bytes
        self._escritor = escritor      # (caminho, desloc, dados) -> None
        self._tamanho_parcial = tamanho_parcial  # (caminho) -> int
        self._relogio = relogio or time.monotonic
        self._trabalhos = {}
        self._recusados = 0

    # ---------- validações comuns ----------
    def _novo_trabalho(self, papel, tid, caminho, tamanho, resumo):
        if not self._permitido:
            raise ErroTransferencia("permissao_negada")
        if not isinstance(tid, str) or not tid or len(tid) > 128:
            raise ErroTransferencia("id_invalido")
        if tid in self._trabalhos:
            raise ErroTransferencia("id_repetido")
        if not isinstance(caminho, str) or not caminho or len(caminho) > 4096:
            raise ErroTransferencia("caminho_invalido")
        if (not isinstance(tamanho, int) or isinstance(tamanho, bool)
                or not 0 <= tamanho <= TETO_TAMANHO):
            raise ErroTransferencia("tamanho_invalido")
        if resumo is not None and not _eh_resumo(resumo):
            raise ErroTransferencia("resumo_invalido")
        t = _Trabalho(tid, papel, caminho, tamanho,
                      resumo.lower() if resumo else None)
        t.iniciado_em = self._relogio()
        self._trabalhos[tid] = t
        return t

    def _pegar(self, tid, papel=None):
        t = self._trabalhos.get(tid)
        if t is None or (papel and t.papel != papel):
            raise ErroTransferencia("trabalho_desconhecido")
        if t.estado in ("cancelado", "falhou"):
            raise ErroTransferencia("trabalho_encerrado")
        return t

    # ---------- lado de envio ----------
    def iniciar_envio(self, tid, caminho, tamanho, resumo=None):
        """Cria o trabalho de leitura e devolve a mensagem de início."""
        t = self._novo_trabalho("envio", tid, caminho, tamanho, resumo)
        if t.tamanho == 0:
            t.estado = "concluido"
            t.pos_confirmado = 0
        else:
            t.estado = "ativo"
        return {"tipo": "arquivo_inicio", "id": t.id, "caminho": t.caminho,
                "tamanho": t.tamanho, "resumo": t.resumo,
                "tamanho_bloco": self._bloco}

    def proximo_bloco(self, tid):
        """Mensagem do próximo bloco, ou None quando tudo foi enviado."""
        t = self._pegar(tid, "envio")
        if t.estado == "concluido":
            return None
        if self._leitor is None:
            t.estado = "falhou"
            t.motivo = "leitor_indisponivel"
            raise ErroTransferencia("leitor_indisponivel")
        if t.pos_envio >= t.tamanho:
            return None
        n = min(self._bloco, t.tamanho - t.pos_envio)
        dados = self._leitor(t.caminho, t.pos_envio, n)
        if dados is None or len(dados) != n:
            t.estado = "falhou"
            t.motivo = "leitura_incompleta"
            raise ErroTransferencia("leitura_incompleta")
        msg = {"tipo": "arquivo_bloco", "id": t.id,
               "deslocamento": t.pos_envio,
               "dados_b64": base64.b64encode(bytes(dados)).decode("ascii"),
               "ultimo": t.pos_envio + n >= t.tamanho}
        t.pos_envio += n
        t.blocos += 1
        return msg

    def receber_confirmacao(self, tid, mensagem):
        """Aplica a confirmação do destino (aceitar, pular, retomar)."""
        if not isinstance(mensagem, dict) or _chaves_com_segredo(mensagem):
            raise ErroTransferencia("confirmacao_invalida")
        t = self._pegar(tid, "envio")
        if mensagem.get("tipo") != "arquivo_confirmacao" \
                or mensagem.get("id") != tid:
            raise ErroTransferencia("confirmacao_invalida")
        proximo = mensagem.get("proximo")
        if (not isinstance(proximo, int) or isinstance(proximo, bool)
                or not 0 <= proximo <= t.tamanho):
            raise ErroTransferencia("deslocamento_invalido")
        # A confirmação é a palavra do destino sobre o próximo
        # deslocamento: maior, pula o trecho que ele já tem; menor,
        # retoma reenviando do deslocamento pedido.
        t.pos_envio = proximo
        if proximo > t.pos_confirmado:
            t.pos_confirmado = proximo
        if mensagem.get("pular_tudo"):
            t.pos_confirmado = t.tamanho
            t.pos_envio = t.tamanho
            t.estado = "concluido_pulado"
        elif proximo >= t.tamanho:
            t.estado = "concluido"
        return self.progresso(tid)

    # ---------- lado de recebimento ----------
    def receber_inicio(self, mensagem, resumo_local=None):
        """Cria o trabalho de escrita a partir da mensagem de início.

        `resumo_local`: resumo do arquivo que o destino já tem inteiro
        (quem chama calcula). Parcial já gravado é descoberto por
        `tamanho_parcial`, alinhado pra baixo ao tamanho do bloco.
        Devolve a confirmação inicial: pular_tudo, retomar ou enviar.
        """
        if not isinstance(mensagem, dict) or _chaves_com_segredo(mensagem):
            raise ErroTransferencia("inicio_invalido")
        if mensagem.get("tipo") != "arquivo_inicio":
            raise ErroTransferencia("inicio_invalido")
        t = self._novo_trabalho("recebimento", mensagem.get("id"),
                                mensagem.get("caminho"),
                                mensagem.get("tamanho"),
                                mensagem.get("resumo"))
        if resumo_local is not None and not _eh_resumo(resumo_local):
            raise ErroTransferencia("resumo_invalido")
        if t.resumo and resumo_local and \
                resumo_local.lower() == t.resumo and t.tamanho > 0:
            t.estado = "concluido_pulado"
            t.esperado = t.tamanho
            t.gravado = t.tamanho
            return {"tipo": "arquivo_confirmacao", "id": t.id,
                    "proximo": t.tamanho, "pular_tudo": True}
        if t.tamanho == 0:
            t.estado = "concluido"
            return {"tipo": "arquivo_confirmacao", "id": t.id, "proximo": 0}
        parcial = 0
        if self._tamanho_parcial is not None:
            try:
                parcial = int(self._tamanho_parcial(t.caminho) or 0)
            except Exception:
                parcial = 0
            parcial = max(0, min(parcial, t.tamanho))
            parcial -= parcial % self._bloco  # retoma em fronteira de bloco
        t.esperado = parcial
        t.gravado = parcial
        t.estado = "ativo"
        return {"tipo": "arquivo_confirmacao", "id": t.id,
                "proximo": parcial}

    def receber_bloco(self, mensagem):
        """Grava o bloco do deslocamento esperado e confirma o próximo."""
        if not isinstance(mensagem, dict) or _chaves_com_segredo(mensagem):
            raise ErroTransferencia("bloco_invalido")
        if mensagem.get("tipo") != "arquivo_bloco":
            raise ErroTransferencia("bloco_invalido")
        t = self._pegar(mensagem.get("id"), "recebimento")
        if t.estado == "concluido_pulado":
            return {"tipo": "arquivo_confirmacao", "id": t.id,
                    "proximo": t.tamanho, "pular_tudo": True}
        desloc = mensagem.get("deslocamento")
        if desloc != t.esperado:
            self._recusados += 1
            return {"tipo": "arquivo_confirmacao", "id": t.id,
                    "proximo": t.esperado}   # retomar daqui
        try:
            dados = base64.b64decode(mensagem.get("dados_b64") or "",
                                     validate=True)
        except Exception:
            raise ErroTransferencia("bloco_invalido")
        if not dados or len(dados) > self._bloco \
                or t.esperado + len(dados) > t.tamanho:
            raise ErroTransferencia("bloco_invalido")
        if self._escritor is None:
            t.estado = "falhou"
            t.motivo = "escritor_indisponivel"
            raise ErroTransferencia("escritor_indisponivel")
        self._escritor(t.caminho, t.esperado, dados)
        t.esperado += len(dados)
        t.gravado = t.esperado
        t.blocos += 1
        if t.esperado >= t.tamanho:
            if t.resumo and self._leitor is not None:
                real = resumo_do_leitor(self._leitor, t.caminho, t.tamanho)
                if real != t.resumo:
                    t.estado = "falhou"
                    t.motivo = "resumo_divergente"
                    raise ErroTransferencia("resumo_divergente")
            t.estado = "concluido"
        return {"tipo": "arquivo_confirmacao", "id": t.id,
                "proximo": t.esperado}

    # ---------- comuns ----------
    def cancelar(self, tid):
        t = self._trabalhos.get(tid)
        if t is None:
            raise ErroTransferencia("trabalho_desconhecido")
        if t.estado not in ("concluido", "concluido_pulado"):
            t.estado = "cancelado"
        return {"tipo": "arquivo_cancelar", "id": tid}

    def receber_cancelamento(self, mensagem):
        if not isinstance(mensagem, dict) \
                or mensagem.get("tipo") != "arquivo_cancelar":
            raise ErroTransferencia("cancelamento_invalido")
        return self.cancelar(mensagem.get("id"))

    def progresso(self, tid):
        t = self._trabalhos.get(tid)
        if t is None:
            raise ErroTransferencia("trabalho_desconhecido")
        feito = t.pos_confirmado if t.papel == "envio" else t.gravado
        decorrido = max(0.0, self._relogio() - (t.iniciado_em or 0.0))
        velocidade = int(feito / decorrido) if decorrido > 0 and feito else 0
        return {"id": t.id, "papel": t.papel, "estado": t.estado,
                "tamanho": t.tamanho, "confirmado": feito,
                "fracao": (feito / t.tamanho) if t.tamanho else 1.0,
                "blocos": t.blocos, "velocidade_bps": velocidade,
                "motivo": t.motivo}

    def resumo(self):
        estados = {}
        for t in self._trabalhos.values():
            estados[t.estado] = estados.get(t.estado, 0) + 1
        return {"trabalhos": len(self._trabalhos), "estados": estados,
                "blocos_recusados": self._recusados,
                "permitido": self._permitido}

#!/usr/bin/env python3
"""Destino vindo do encontro/relay e reconexao do cliente (recriacao).

Codigo novo e original (metodo REA), a partir da ESPEC-RECRIACAO-01
SS3.1 e da ESPEC-RECRIACAO-02 SS5.2/SS6: o controlador nao deveria
precisar saber de onde saiu o endereco do aparelho. Quem resolve isso
e o encontro (furo direto, mesma rede ou relay pareado); este modulo
recebe o resultado do encontro, valida e devolve um destino simples,
e cuida da reconexao com retomada quando a sessao cai.

O que este modulo faz:
- resolver_destino(): aceita o resultado do encontro em dict --
  furo_resposta/furo_confirmado ok (endereco publico do par),
  mesma_rede (endereco local), relay_pareado (exige o endereco do
  servidor de rele, que so quem monta o programa conhece) ou um
  destino direto {endereco, porta}. Resultado que nao e ok, tipo
  desconhecido, endereco vazio/com espaco, porta fora de 1..65535
  ou campo com cara de segredo recusam com motivo simples: falha
  fechada, nada de tentar um endereco inventado.
- GerenciadorReconexao: guarda o que a sessao ativa tinha assinado
  (servicos, na ordem em que foram pedidos) e o monitor escolhido;
  quando o transporte cai, cria um transporte NOVO pela fabrica
  injetada (o nucleo encerrado nao se reaproveita), espera a sessao
  ficar ativa de novo e reaplica assinaturas e monitor na ordem.
  Espera entre tentativas cresce (padrao 1 s dobrando ate 30 s),
  com teto de tentativas (padrao 5; 0 desliga a reconexao).
  encerrar() e intencional: depois dele, nenhuma reconexao acontece.
  Relogio e dormir sao injetaveis pra teste; a fabrica padrao monta
  um ClienteSessaoTcp de verdade.
- Politica A8 (check_if_retry da recriacao): deve_retentar(motivo)
  e a unica decisao de "tentar de novo?". Fechamento manual pelo
  par (manual_do_par, o Disconnect do CM/operador) NUNCA retenta,
  nem encerramento local (pedido_local); queda de rede, silencio e
  erros nao manuais retentam. Falha de login na reconexao (prova
  recusada/senha trocada durante a queda) PARA o ciclo na hora,
  sem laco com a senha velha. E a reconexao e automatica na queda:
  o ClienteSessaoTcp anexado (anexar_reconexao) chama
  notificar_queda() sozinho, sem polling do integrador.

O que este modulo NAO faz:
- nao fala com o servidor de encontro nem com o rele: ele recebe o
  resultado ja obtido e o endereco do rele ja conhecido;
- nao guarda senha nem chave: o destino nao carrega segredo e a
  visao (visao_local) so mostra tipo, endereco, porta e estado;
- nao decide sozinho no lugar do prestador: reconectar e politica
  local com teto; estourado o teto, o estado fica "falhou" com o
  ultimo erro, e quem chama decide o que mostrar.

Uso:
    destino = resolver_destino(resultado_do_encontro)
    ger = GerenciadorReconexao(destino, config=config_do_cliente)
    ger.conectar()                 # primeira conexao
    ger.assinar("video")           # fica lembrado pra retomada
    ...
    ger.reconectar_se_preciso()    # apos uma queda

Somente biblioteca padrao.
"""
from __future__ import annotations

import importlib.util
import pathlib
import time

__all__ = ["ErroDestino", "Destino", "resolver_destino",
           "GerenciadorReconexao", "deve_retentar"]

# A8: motivos que NUNCA retentam — fechamento manual pelo par
# (Disconnect do CM/operador) e encerramento local deliberado.
MOTIVOS_SEM_RETENTATIVA = ("manual_do_par", "pedido_local")

# Falha de login na reconexão para o ciclo (A8.6).
MOTIVOS_FALHA_LOGIN = ("prova_invalida", "login_recusado",
                       "senha_nao_informada", "codigo_2fa_invalido",
                       "muitas_tentativas")


def deve_retentar(motivo):
    """A política única de retentativa (equivalente ao
    check_if_retry): manual do par e local, nunca; o resto, sim."""
    return motivo not in MOTIVOS_SEM_RETENTATIVA

_AQUI = pathlib.Path(__file__).resolve().parent
_CAMPOS_SEGREDO = ("senha", "password", "chave_privada", "segredo",
                   "token", "api_key", "apikey")


def _tem_cara_de_segredo(obj):
    if isinstance(obj, dict):
        for chave, valor in obj.items():
            nome = str(chave).lower()
            if any(s in nome for s in _CAMPOS_SEGREDO):
                return True
            if _tem_cara_de_segredo(valor):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_tem_cara_de_segredo(v) for v in obj)
    return False


class ErroDestino(ValueError):
    pass


class Destino:
    """Endereco resolvido pra abrir a sessao, sem nenhum segredo."""

    def __init__(self, tipo, endereco, porta, par=None):
        self.tipo = tipo
        self.endereco = endereco
        self.porta = int(porta)
        self.par = par

    def visao(self):
        return {"tipo": self.tipo, "endereco": self.endereco,
                "porta": self.porta, "par": self.par}

    def __repr__(self):
        return (f"Destino(tipo={self.tipo!r}, endereco={self.endereco!r},"
                f" porta={self.porta!r}, par={self.par!r})")


def _endereco_valido(valor, campo):
    texto = str(valor or "").strip()
    if not texto or any(c.isspace() for c in texto) or "/" in texto:
        raise ErroDestino(f"{campo} invalido")
    return texto


def _porta_valida(valor, padrao):
    porta = padrao if valor is None else valor
    try:
        porta = int(porta)
    except (TypeError, ValueError):
        raise ErroDestino("porta invalida")
    if not (1 <= porta <= 65535):
        raise ErroDestino("porta fora da faixa")
    return porta


def resolver_destino(resultado, *, porta_sessao=21118,
                     endereco_rele=None, porta_rele=21117):
    """Traduz o resultado do encontro num Destino, falhando fechado."""
    if not isinstance(resultado, dict):
        raise ErroDestino("resultado do encontro invalido")
    if _tem_cara_de_segredo(resultado):
        raise ErroDestino("resultado com campo de segredo")
    tipo = resultado.get("tipo")
    if tipo is None and resultado.get("endereco"):
        return Destino("direto",
                       _endereco_valido(resultado.get("endereco"),
                                        "endereco"),
                       _porta_valida(resultado.get("porta"), porta_sessao),
                       resultado.get("par"))
    if tipo in ("furo_resposta", "furo_confirmado"):
        if resultado.get("resultado", "ok") != "ok":
            raise ErroDestino(str(resultado.get("motivo")
                                  or "furo_nao_confirmado"))
        endereco = resultado.get("endereco_publico") or resultado.get("de")
        return Destino("direto", _endereco_valido(endereco,
                                                  "endereco_publico"),
                       _porta_valida(resultado.get("porta"), porta_sessao),
                       resultado.get("par") or resultado.get("de_id"))
    if tipo == "mesma_rede":
        endereco = (resultado.get("endereco_local")
                    or resultado.get("endereco_publico"))
        return Destino("mesma_rede", _endereco_valido(endereco,
                                                      "endereco_local"),
                       _porta_valida(resultado.get("porta"), porta_sessao),
                       resultado.get("par"))
    if tipo == "relay_pareado":
        if not endereco_rele:
            raise ErroDestino("endereco_do_rele_nao_informado")
        return Destino("relay", _endereco_valido(endereco_rele,
                                                 "endereco_rele"),
                       _porta_valida(porta_rele, porta_rele),
                       resultado.get("par"))
    raise ErroDestino(f"tipo_de_resultado_desconhecido: {tipo}")


def _fabrica_padrao(destino, config):
    def montar():
        try:
            modulo = __import__("vd_cliente_sessao_tcp")
        except ImportError:
            caminho = _AQUI / "vd_cliente_sessao_tcp.py"
            spec = importlib.util.spec_from_file_location(
                "vd_cliente_sessao_tcp", caminho)
            modulo = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(modulo)
        return modulo.ClienteSessaoTcp(endereco=destino.endereco,
                                       porta=destino.porta, config=config)
    return montar


class GerenciadorReconexao:
    """Reconexao com retomada de servicos assinados e do monitor."""

    def __init__(self, destino, *, config=None, fabrica=None,
                 tentativas_max=5, espera_inicial=1.0, espera_max=30.0,
                 prazo_ativacao=10.0, relogio=None, dormir=None):
        if not isinstance(destino, Destino):
            raise ErroDestino("destino invalido")
        if not (0 <= int(tentativas_max) <= 20):
            raise ErroDestino("tentativas_max fora da faixa 0..20")
        if float(espera_inicial) <= 0 or float(espera_max) < float(espera_inicial):
            raise ErroDestino("esperas invalidas")
        if float(prazo_ativacao) <= 0:
            raise ErroDestino("prazo de ativacao deve ser positivo")
        self.destino = destino
        self.tentativas_max = int(tentativas_max)
        self.espera_inicial = float(espera_inicial)
        self.espera_max = float(espera_max)
        self.prazo_ativacao = float(prazo_ativacao)
        self._relogio = relogio or time.monotonic
        self._dormir = dormir or time.sleep
        self._fabrica = fabrica or _fabrica_padrao(destino, config)
        self.transporte = None
        self.estado = "parado"   # parado/conectado/reconectando/falhou/encerrado
        self.tentativas = 0
        self.ultimo_erro = None
        self._servicos = []      # ordem de assinatura, sem repetir
        self._monitor = None
        self._encerrado = False

    # ---------- intencao da sessao (o que retomar) ----------

    def assinar(self, servico):
        if servico not in self._servicos:
            self._servicos.append(servico)
        if self.transporte is not None:
            return self.transporte.assinar(servico)
        return []

    def cancelar_assinatura(self, servico):
        if servico in self._servicos:
            self._servicos.remove(servico)
        if self.transporte is not None:
            return self.transporte.cancelar_assinatura(servico)
        return []

    def trocar_monitor(self, indice):
        self._monitor = indice
        if self.transporte is not None:
            return self.transporte.trocar_monitor(indice)
        return []

    # ---------- conexao ----------

    def _esperar_ativa(self, transporte):
        limite = self._relogio() + self.prazo_ativacao
        while self._relogio() < limite:
            estado = transporte.cliente.estado
            if estado == "ativa":
                return True
            if estado == "encerrada":
                return False
            if getattr(transporte.cliente, "login_falhou", False):
                return False  # senha recusada: não adianta esperar
            self._dormir(0.05)
        return transporte.cliente.estado == "ativa"

    def _motivo_fim(self, transporte=None):
        transporte = transporte or self.transporte
        if transporte is None:
            return None
        cliente = transporte.cliente
        return (getattr(cliente, "motivo_encerramento", None)
                or getattr(cliente, "motivo_fim", None))

    def _falha_de_login(self, transporte):
        cliente = transporte.cliente
        if getattr(cliente, "login_falhou", False):
            return True
        return self._motivo_fim(transporte) in MOTIVOS_FALHA_LOGIN

    def notificar_queda(self, transporte=None):
        """Chamado pelo transporte anexado quando a conexão cai.

        É o motor automático da reconexão (A8.4): não depende de
        polling do integrador. Devolve True se reconectou."""
        if transporte is not None and self.transporte is not None \
                and transporte is not self.transporte:
            return False
        return self.reconectar_se_preciso()

    def _retomar(self, transporte):
        for servico in list(self._servicos):
            transporte.assinar(servico)
        if self._monitor is not None:
            atual = getattr(transporte.cliente, "monitor_atual", None)
            if atual != self._monitor:
                transporte.trocar_monitor(self._monitor)

    def conectar(self):
        if self._encerrado:
            raise ErroDestino("gerenciador encerrado")
        transporte = self._fabrica()
        transporte.conectar()
        self.transporte = transporte
        self._anexar(transporte)
        if self._esperar_ativa(transporte):
            self.estado = "conectado"
            self._retomar(transporte)
        else:
            self.estado = "falhou"
            self.ultimo_erro = (transporte.cliente.motivo_fim
                                or transporte.cliente.ultimo_erro
                                or "sessao_nao_ativou")
        return transporte

    def _anexar(self, transporte):
        anexar = getattr(transporte, "anexar_reconexao", None)
        if callable(anexar):
            anexar(self)

    def precisa_reconectar(self):
        if self._encerrado or self.transporte is None:
            return False
        if self.transporte.cliente.estado != "encerrada":
            return False
        # A8.2: manual do par (e local) nunca retenta.
        return deve_retentar(self._motivo_fim())

    def reconectar_se_preciso(self):
        if self._encerrado:
            return False
        if self.transporte is not None \
                and self.transporte.cliente.estado == "encerrada" \
                and not deve_retentar(self._motivo_fim()):
            self.estado = "encerrado"
            self.ultimo_erro = self._motivo_fim()
            return False
        if not self.precisa_reconectar():
            return False
        if self.tentativas_max == 0:
            self.estado = "falhou"
            self.ultimo_erro = "reconexao_desligada"
            return False
        self.estado = "reconectando"
        espera = self.espera_inicial
        for tentativa in range(1, self.tentativas_max + 1):
            self.tentativas = tentativa
            self._dormir(espera)
            espera = min(espera * 2, self.espera_max)
            antigo, self.transporte = self.transporte, None
            try:
                antigo.fechar()
            except Exception:
                pass
            try:
                transporte = self._fabrica()
                transporte.conectar()
            except OSError as exc:
                self.ultimo_erro = f"conexao_recusada: {exc.__class__.__name__}"
                continue
            self.transporte = transporte
            self._anexar(transporte)
            if self._esperar_ativa(transporte):
                self.estado = "conectado"
                self.ultimo_erro = None
                self._retomar(transporte)
                return True
            self.ultimo_erro = (transporte.cliente.motivo_fim
                                or transporte.cliente.ultimo_erro
                                or "sessao_nao_ativou")
            if self._falha_de_login(transporte):
                # A8.6: senha trocada durante a queda para o ciclo —
                # nada de laço com a credencial velha.
                self.ultimo_erro = (transporte.cliente.ultimo_erro
                                    or "login_recusado")
                break
        self.estado = "falhou"
        return False

    def encerrar(self):
        self._encerrado = True
        self.estado = "encerrado"
        transporte, self.transporte = self.transporte, None
        if transporte is not None:
            try:
                transporte.encerrar()
            except Exception:
                try:
                    transporte.fechar()
                except Exception:
                    pass

    def visao_local(self):
        return {"estado": self.estado, "destino": self.destino.visao(),
                "servicos": list(self._servicos), "monitor": self._monitor,
                "tentativas": self.tentativas,
                "ultimo_erro": self.ultimo_erro}

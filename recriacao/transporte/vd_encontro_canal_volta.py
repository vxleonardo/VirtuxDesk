"""Envelope lacrado das voltas do encontro (TCP e UDP).

Codigo novo e original (metodo REA), escrito a partir do
comportamento descrito na ESPEC-RECRIACAO-02 (secao 4.1, passo 3 e
secao 5.1): depois que a troca de chaves de `vd_encontro_canal`
estabelece o canal entre o aparelho e o servidor de encontro, as
mensagens do encontro nao viajam mais em claro — viajam lacradas.

Este modulo e a parte comum das duas voltas (a de fluxo TCP e a de
datagrama UDP do servidor de encontro), pra nenhuma das duas
reinventar o formato:

- `lacrar_mensagem(canal, mensagem)` transforma a mensagem (objeto
  JSON) no envelope `{"tipo": "lacrado", "dados": <base64>}`: o JSON
  em UTF-8 lacrado pelo canal, em base64 pra caber no fio de texto
  das duas voltas (linha JSON no TCP, datagrama JSON no UDP);
- `abrir_mensagem(canal, envelope)` faz o caminho inverso e recusa,
  com ValueError: envelope que nao e objeto, tipo diferente de
  "lacrado", base64 invalido, pacote que o canal recusa (adulterado,
  repetido ou fora de ordem — a recusa e do proprio canal) e corpo
  aberto que nao e um objeto JSON;
- mensagem com cara de segredo (campo de senha/token/chave privada
  e afins, em qualquer nivel) e recusada ANTES de lacrar: o canal
  cifrado nao vira desculpa pra trafegar segredo que o protocolo do
  encontro nao tem — o registro manda a chave PUBLICA do aparelho,
  que nao e segredo e nao casa com a lista;
- sem canal estabelecido, as duas funcoes falham fechado: quem chama
  decide se a volta roda em claro (servidor sem chave configurada,
  como a especificacao preve) ou se encerra — este modulo nunca cai
  pro claro sozinho.

Somente biblioteca padrao.
"""

from __future__ import annotations

import base64
import json

__all__ = ["TIPO_LACRADO", "abrir_mensagem", "lacrar_mensagem"]

TIPO_LACRADO = "lacrado"

_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "chave_privada",
                   "chave_sessao", "api_key", "apikey")


def _tem_cara_de_segredo(mensagem) -> bool:
    if isinstance(mensagem, dict):
        for chave, valor in mensagem.items():
            nome = str(chave).lower()
            if any(trecho in nome for trecho in _CAMPOS_SEGREDO):
                return True
            if _tem_cara_de_segredo(valor):
                return True
    elif isinstance(mensagem, (list, tuple)):
        return any(_tem_cara_de_segredo(item) for item in mensagem)
    return False


def lacrar_mensagem(canal, mensagem: dict) -> dict:
    """Lacra a mensagem no envelope que viaja na volta.

    `canal` e um CanalEncontroServidor ou CanalEncontroAparelho ja
    estabelecido de `vd_encontro_canal`. Devolve o envelope
    {"tipo": "lacrado", "dados": base64}. Recusa mensagem que nao e
    objeto e mensagem com campo de segredo.
    """
    if canal is None:
        raise ValueError("lacrar pede um canal estabelecido")
    if not isinstance(mensagem, dict):
        raise ValueError("mensagem do encontro precisa ser um objeto")
    if _tem_cara_de_segredo(mensagem):
        raise ValueError("mensagem com campo de segredo recusada")
    corpo = json.dumps(mensagem, ensure_ascii=False).encode("utf-8")
    lacrado = canal.lacrar(corpo)
    return {"tipo": TIPO_LACRADO,
            "dados": base64.b64encode(lacrado).decode("ascii")}


def abrir_mensagem(canal, envelope: dict) -> dict:
    """Abre o envelope lacrado e devolve a mensagem original.

    Recusa envelope malformado e qualquer pacote que o canal recuse
    (adulterado, repetido, fora de ordem ou canal nao estabelecido).
    """
    if canal is None:
        raise ValueError("abrir pede um canal estabelecido")
    if not isinstance(envelope, dict) or envelope.get("tipo") != TIPO_LACRADO:
        raise ValueError("envelope lacrado esperado")
    dados = envelope.get("dados")
    if not isinstance(dados, str) or not dados:
        raise ValueError("envelope sem dados lacrados")
    try:
        pacote = base64.b64decode(dados.encode("ascii"), validate=True)
    except (ValueError, UnicodeEncodeError):
        raise ValueError("dados do envelope nao sao base64 valido")
    corpo = canal.abrir(pacote)
    try:
        mensagem = json.loads(corpo.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ValueError("corpo aberto nao e JSON valido")
    if not isinstance(mensagem, dict):
        raise ValueError("corpo aberto nao e um objeto JSON")
    return mensagem

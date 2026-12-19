"""Catálogo local de fornecedores e modelos do assistente do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. O painel pede ao
prestador um modelo no formato fornecedor:modelo, digitado à mão. Digitar
à mão erra fácil: troca o fornecedor, inventa o nome ou esquece os dois
pontos. Este catálogo resolve isso sem rede e sem backend:

- lista os fornecedores conhecidos, com rótulo simples pro painel;
- diz, pra cada fornecedor, que ele precisa de chave ou roda local;
- analisa um texto de modelo e devolve fornecedor e nome separados,
  com avisos em linguagem simples quando algo está fora do catálogo;
- aceita modelo personalizado: fora do catálogo é aviso, nunca bloqueio,
  porque o prestador pode usar um serviço compatível próprio.

Nenhum modelo concreto é fixado aqui de propósito: os nomes mudam rápido
demais pra ficarem gravados no código. O catálogo guarda o fornecedor e o
formato; o nome do modelo quem escolhe é o prestador, no painel.
"""

from __future__ import annotations

FORNECEDORES = (
    {
        "id": "openai",
        "rotulo": "OpenAI",
        "precisa_chave": True,
        "ajuda": "Usa a sua chave da OpenAI.",
    },
    {
        "id": "anthropic",
        "rotulo": "Anthropic (Claude)",
        "precisa_chave": True,
        "ajuda": "Usa a sua chave da Anthropic.",
    },
    {
        "id": "google",
        "rotulo": "Google (Gemini)",
        "precisa_chave": True,
        "ajuda": "Usa a sua chave do Google AI Studio.",
    },
    {
        "id": "openrouter",
        "rotulo": "OpenRouter",
        "precisa_chave": True,
        "ajuda": "Uma chave só pra vários modelos, pelo OpenRouter.",
    },
    {
        "id": "ollama",
        "rotulo": "Ollama (nesta máquina)",
        "precisa_chave": False,
        "ajuda": "Modelo rodando na sua máquina. Não precisa de chave.",
    },
    {
        "id": "personalizado",
        "rotulo": "Outro serviço compatível",
        "precisa_chave": True,
        "ajuda": "Serviço compatível com a API que você indicar.",
    },
)


def fornecedores() -> list[dict]:
    """Lista segura pro painel montar a escolha de fornecedor."""
    return [dict(item) for item in FORNECEDORES]


def fornecedor(fornecedor_id: str) -> dict | None:
    alvo = (fornecedor_id or "").strip().lower()
    for item in FORNECEDORES:
        if item["id"] == alvo:
            return dict(item)
    return None


def analisar_modelo(texto: str) -> dict:
    """Separa fornecedor e modelo e aponta o que conferir, sem bloquear.

    Devolve sempre um dict com: ok (formato válido), fornecedor, modelo,
    conhecido (fornecedor está no catálogo), precisa_chave (quando o
    fornecedor é conhecido) e avisos, em linguagem simples.
    """
    bruto = (texto or "").strip()
    avisos: list[str] = []
    if not bruto:
        return {
            "ok": False,
            "fornecedor": "",
            "modelo": "",
            "conhecido": False,
            "precisa_chave": True,
            "avisos": ["Escolha um fornecedor e um modelo."],
        }
    if ":" not in bruto:
        return {
            "ok": False,
            "fornecedor": "",
            "modelo": bruto,
            "conhecido": False,
            "precisa_chave": True,
            "avisos": ["Use o formato fornecedor:modelo, com dois pontos no meio."],
        }
    nome_fornecedor, _, nome_modelo = bruto.partition(":")
    nome_fornecedor = nome_fornecedor.strip().lower()
    nome_modelo = nome_modelo.strip()
    if not nome_modelo:
        avisos.append("Falta o nome do modelo depois dos dois pontos.")
    item = fornecedor(nome_fornecedor)
    conhecido = item is not None
    if not conhecido:
        avisos.append(
            "Fornecedor fora da lista conhecida. Confira a escrita; "
            "se for um serviço seu, tudo bem seguir."
        )
    precisa_chave = True if item is None else bool(item["precisa_chave"])
    if conhecido and not precisa_chave:
        avisos.append("Este fornecedor roda na sua máquina e não pede chave.")
    return {
        "ok": bool(nome_fornecedor and nome_modelo),
        "fornecedor": nome_fornecedor,
        "modelo": nome_modelo,
        "conhecido": conhecido,
        "precisa_chave": precisa_chave,
        "avisos": avisos,
    }


def montar_modelo(fornecedor_id: str, nome_modelo: str) -> str:
    """Monta o texto fornecedor:modelo a partir da escolha do painel."""
    f = (fornecedor_id or "").strip().lower()
    m = (nome_modelo or "").strip()
    if not f:
        raise ValueError("Escolha um fornecedor.")
    if not m:
        raise ValueError("Escreva o nome do modelo.")
    if ":" in m:
        raise ValueError("O nome do modelo não leva dois pontos; o fornecedor vai separado.")
    return "%s:%s" % (f, m)


def conferir_com_chave(texto_modelo: str, tem_chave: bool) -> list[str]:
    """Avisos cruzando modelo e chave guardada, pro painel mostrar."""
    analise = analisar_modelo(texto_modelo)
    avisos = list(analise["avisos"])
    if analise["ok"] and analise["precisa_chave"] and not tem_chave:
        avisos.append("Este fornecedor pede chave. Cole a sua chave pra poder usar.")
    if analise["ok"] and not analise["precisa_chave"] and tem_chave:
        avisos.append("Você tem uma chave guardada, mas este fornecedor não usa chave.")
    return avisos

# Assistente de IA do Virtux Desk

O assistente de IA (apelido do projeto: "skydive") é uma função **do
prestador de serviço**, nunca do cliente que está sendo atendido.

Durante uma sessão de acesso remoto, o prestador pede uma tarefa em texto
simples ("abre o navegador e entra no site X", "clica em salvar", e por aí
vai) e o assistente enxerga a tela da sessão e executa clicando e digitando
na máquina do cliente, pela própria sessão. O prestador supervisiona o
tempo todo: **mexer o mouse ou o teclado pausa o assistente na hora**, e
tudo que ele faz fica registrado em log.

## Como funciona

O cérebro do assistente é o **Freefall**, um projeto open source separado
(agente de voz e tela estilo o Skydive da OpenAI), que roda como **processo
companheiro** (sidecar) ao lado do Virtux Desk. O Virtux Desk não carrega o
código do Freefall dentro de si: ele só sabe localizar, configurar, lançar
e parar o companheiro, e mostrar o que ele está fazendo.

Peças desta pasta:

| Arquivo | O que é |
| --- | --- |
| `freefall-virtux.json` | Configuração padrão do assistente no nosso produto. |
| `launch_assistant.py` | Lançador fino e auditável (Python puro, só biblioteca padrão). Lê a configuração, valida, localiza o Freefall, roda o pedido e registra tudo no log. |
| `request.txt` | Criado pelo painel do app a cada pedido: é o texto que o prestador digitou. |
| `stop.flag` | Criado pelo painel quando o prestador aperta Parar. O lançador vê o arquivo e encerra o Freefall. |
| `assistant.log` | Log de ações da sessão (nome definido por `log_file` na configuração). |

## Pré-requisitos

1. **Freefall instalado** no computador do prestador, com o comando
   `freefall` acessível no PATH, ou a variável de ambiente
   `VIRTUX_FREEFALL_CMD` apontando pro comando dele (aceita comando com
   argumentos, por exemplo `python -m freefall`).
2. **Python 3** no PATH (`python`, `python3` ou `py`), pro lançador.
3. Um **modelo configurado** no campo `model` da configuração (abaixo) e a
   chave de API correspondente configurada **no próprio Freefall**, no
   computador do prestador. Nenhuma chave de API entra neste repositório,
   em nenhum arquivo.

## Como o app localiza e lança o companheiro

O painel do assistente (botão de faísca na barra da sessão, do lado de quem
controla) procura a pasta do assistente nesta ordem:

1. Variável de ambiente `VIRTUX_ASSISTANT_DIR`.
2. Pasta `assistant` ao lado do executável do Virtux Desk.
3. Pasta `assistant` na pasta de trabalho atual do app.

Achando a pasta (ela precisa conter `launch_assistant.py`), o painel:

- lê `freefall-virtux.json` pra saber se está habilitado, o modelo e o modo;
- grava o pedido do prestador em `request.txt` e apaga um `stop.flag`
  esquecido;
- lança `python launch_assistant.py` com a variável `VIRTUX_PARENT_PID`
  apontando pro processo do app: se o Virtux Desk fechar, o lançador
  encerra o Freefall junto;
- mostra no painel o estado (parado ou em execução) e as últimas linhas do
  log, relidas a cada 2 segundos.

Parar é o caminho inverso: o painel cria `stop.flag`, o lançador encerra o
Freefall com educação (e força depois de 5 segundos, se precisar), e o
painel derruba o lançador se ele não sair sozinho.

## Configuração: freefall-virtux.json

| Campo | Significado |
| --- | --- |
| `enabled` | Liga/desliga o assistente. Padrão: `false`. Com `false`, o lançador sai com código 2 e o painel mostra "não configurado". |
| `model` | Modelo no formato do Freefall, `fornecedor:modelo`. Exemplos: `openai:...`, `anthropic:...`, `ollama:...` (local). Padrão: vazio (o prestador escolhe; sem modelo o lançador sai com código 3). |
| `mode` | `dry-run` (padrão): o Freefall mostra o que faria, sem clicar de verdade. `drive`: executa na sessão (o lançador passa `--live` pro Freefall). Só mude pra `drive` de propósito. |
| `capture_scope` | `session-window`: o assistente só deve enxergar e agir na janela da sessão remota. É o único valor aceito nesta versão (outro valor = erro de configuração, código 6). |
| `log_file` | Nome do arquivo de log dentro desta pasta. Padrão: `assistant.log`. |

Códigos de saída do lançador: 0 normal, 2 desabilitado, 3 sem modelo,
4 Freefall não encontrado, 5 sem pedido, 6 configuração inválida. Todos os
erros também são escritos no log, em linguagem simples, sem traceback.

## Segurança e supervisão

- O assistente é do prestador e só existe na janela de quem controla. No
  lado de quem é controlado não há painel nem botão nenhum.
- O modo padrão é `dry-run`: nada é clicado até o prestador trocar o modo
  de propósito.
- O gate de segurança antes de ações sensíveis (enviar, apagar, pagar,
  digitar senha) e a pausa imediata quando o prestador mexe no mouse ou no
  teclado são comportamentos do próprio Freefall, que roda no computador
  do prestador focado na janela da sessão.
- Escopo honesto desta versão: o `capture_scope` é uma regra declarada e
  validada pela integração. Quem garante o foco na janela da sessão é o
  prestador, que está supervisionando. Um recorte técnico de captura só
  pra janela da sessão fica pras próximas etapas.
- Cada início, pedido, saída do Freefall e encerramento vai pro log da
  sessão, com data e hora.

## Licença e atribuição

O Virtux Desk é baseado no RustDesk (AGPL). O assistente usa o **Freefall**
como projeto separado e independente:

- Freefall, de Walid Boulanouar e contribuidores.
  Repositório: https://github.com/walidboulanouar/freefall
- Licença do Freefall: **MIT**. Copyright (c) os autores do Freefall.
- Esta pasta não copia código do Freefall: ela só o invoca como processo
  externo, do jeito que a licença e o desenho do projeto permitem.

## O que fica pras próximas etapas

- Desenho fino do painel nas etapas 13/14 do redesign (hoje o painel é um
  diálogo simples aberto pelo botão da barra da sessão).
- Tela de configurações do assistente dentro do app (hoje a configuração é
  o arquivo JSON desta pasta).
- Recorte de captura restrito à janela da sessão e pedido por voz.

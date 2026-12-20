# Ponte FFI — recriação

A nossa versão da fronteira entre a interface (Flutter/Dart) e o
núcleo, escrita do zero em Python puro (biblioteca padrão) a partir de
`branding/ESPEC-RECRIACAO-01-arquitetura.md` (§6).

É um desenho próprio da fronteira, não uma cópia da ponte original:
nada de código gerado foi reproduzido. O protocolo interno é em dict
e não é compatível com o original de propósito.

Arquivo: `vd_ponte_ffi.py` (um arquivo só, sem dependências).

## O que faz

- Inventário por grupos, como lista de verificação da superfície:
  `main_*` (janela principal e estado global), `session_*` (uma
  sessão remota), `cm_*` (gerenciador de conexões) e utilitárias.
  Função fora do inventário, grupo desconhecido ou registro
  duplicado falham na hora.
- Backend injetável: a ponte chama métodos do backend com o mesmo
  nome da função registrada; a interface nunca toca objeto interno
  do núcleo.
- Sessões por identificador opaco (`vd-sessao-N`): o objeto real da
  sessão fica guardado na ponte; fechar invalida o identificador e
  qualquer chamada com ele falha fechada (`sessao_fechada`).
- Chamadas síncronas e assíncronas marcadas no inventário: chamar
  pelo caminho errado é erro; a assíncrona devolve um identificador
  de tarefa e o resultado é recuperado por `resultado_async()`.
- Eventos do núcleo pra interface por fila com cursor (fluxo global
  e fluxo por sessão): a interface lê só o que é novo, e um cursor
  fora da faixa avisa que recomeçou.
- Auditoria da fronteira sem segredos: argumentos de opções
  sensíveis (senha, token, chave) entram só mascarados, e erro do
  backend é traduzido pra código estável sem carregar a mensagem
  original.

## Uso

```python
ponte = PonteFFI(backend)
ponte.registrar("main_get_version", sincrona=True)
ponte.registrar("session_login", de_sessao=True)
versao = ponte.chamar("main_get_version")
sid = ponte.abrir_sessao(objeto_real_da_sessao)
tarefa = ponte.chamar_async("session_login", {"sessao": sid, "senha": "..."})
```

## Backend ligado: grupo session

Arquivo: `vd_ponte_sessao.py` (original, sem dependências além do
cliente de sessão recriado).

- `BackendSessao` liga o `ClienteSessao` real atrás do inventário:
  11 funções `session_*` (iniciar, receber, estado, encerrar,
  assinar/cancelar serviço, trocar monitor, test_delay, enviar
  entrada/clipboard/arquivo). Só `session_estado` é síncrona.
- Cada sessão da ponte guarda o cliente real e a função `entregar`,
  que leva as mensagens de saída pro transporte. A senha e a prova
  ficam dentro do cliente e nunca passam pela ponte.
- Toda função devolve a visão local segura do cliente, que é o que
  a interface mostra.
- Validado com os núcleos reais dos dois lados: login completo
  através da ponte contra o `ServidorSessao` recriado, codec
  negociado, serviços, test_delay com atraso medido, troca de
  monitor, clipboard, encerramento falhando fechado depois e senha
  errada recusada. 19 verificações passaram.

## Backend ligado: grupo main

Arquivo: `vd_ponte_principal.py` (original, sem dependencias alem da
fundacao recriada).

- `BackendPrincipal` liga a configuracao do aparelho e a identidade
  reais atras do inventario: 10 funcoes `main_*` (versao, estado,
  meu ID, UUID, identidade publica, opcoes e opcao — sincronas;
  definir opcao, definir opcoes em lote e trocar ID — assincronas).
- So a parte publica da identidade sai: chave publica e impressao
  digital curta. A semente/chave privada nunca passa pela ponte.
- Opcoes em conjunto fechado (servidor, qualidade padrao, gravar
  sessao): nome com cara de segredo ou desconhecido recusado, lote
  atomico (valida tudo antes de aplicar e salvar uma vez) e escrita
  que falha restaura o valor anterior.
- Validado com os nucleos reais da fundacao em pasta temporaria:
  leituras coerentes, opcao persistida, lote invalido sem aplicar
  nada, troca de ID persistida e ID invalido recusado. 23
  verificacoes passaram.


## Backend ligado: grupo cm

Arquivo: `vd_ponte_cm.py` (original, sem dependencias alem do
servidor de sessao recriado).

- `BackendCM` liga o `ServidorSessao` real atras do inventario:
  9 funcoes `cm_*` (listar, estado, detalhe e auditoria —
  sincronas; aprovar, recusar, definir permissoes, encerrar e
  encerrar todas — assincronas).
- A conexao atendida e enderecada pelo identificador que a propria
  visao do CM publica; identificador desconhecido ou ja encerrado
  falha fechado, e a visao nasce sem segredos no nucleo.
- Aceitar a conexao e aceitar o acesso sao coisas separadas:
  aprovar so vale pra quem esta em aguardando_aprovacao (usa o
  `aprovar()` do nucleo); fora desse estado nada e inventado e a
  visao real volta. As respostas pro par saem pela funcao
  `entregar(sessao, mensagens)` injetavel.
- Motivo de recusa/encerramento com cara de segredo e recusado
  antes de tocar na sessao; a auditoria sai limitada (1 a 200
  linhas) e por construcao do nucleo nao carrega senha nem prova.
- Validado com o nucleo real: conexao conduzida ate
  aguardando_aprovacao, aprovacao ativando com login_ok entregue,
  recusa encerrando, encerrar em estados diferentes, encerrar
  todas e caminhos sincrono/assincrono trocados recusados. 23
  verificacoes passaram.
- Grade de permissoes editavel: `cm_definir_permissoes` delega ao
  `definir_permissoes()` do nucleo (teto concedido no login; em
  aguardando_aprovacao edita o pendente, na ativa vale na hora e
  o aviso `permissoes_atualizadas` sai pela `entregar`). Com isso
  a ponte fecha a ultima pendencia prevista: os 4 grupos ligados
  e a grade do CM editavel ao vivo. Validado com 24 verificacoes
  junto do nucleo (grade no pendente e na ativa, fora do teto e
  desconhecida recusadas, somente-ver sem teto, efeito imediato
  no servico de entrada e registro na ponte).

## Backend ligado: grupo util

Arquivo: `vd_ponte_util.py` (original, sem dependencias alem da
biblioteca padrao).

- `BackendUtil` fecha o ultimo grupo do inventario: 10 funcoes
  `util_*` (versao, plataforma, verificar, traduzir e ambiente —
  sincronas; instalar, desinstalar, iniciar/parar/reiniciar
  servico — assincronas).
- Verificacoes (`instalado`, `servico_rodando`, `administrador`,
  `portatil`) sao sondas injetaveis; sem sonda, valem False
  (falha fechada), e a plataforma sai do sistema real.
- Acoes de servico/instalacao passam por um executor injetavel;
  o padrao e dry-run, que so registra o pedido. Traducao usa
  catalogo injetavel e nao inventa texto; `util_ambiente` so
  responde nomes de uma lista fechada e recusa segredo.
- Validado com a `PonteFFI` real: inventario, caminhos
  sincrono/assincrono, sondas, traducao, ambiente e dry-run.
  17 verificacoes passaram.


## Backend ligado: descoberta LAN (grupo main)

Arquivo: `vd_ponte_descoberta.py` (original, sem dependencias alem
do nucleo de descoberta recriado).

- `BackendDescoberta` liga a `DescobertaLan` real atras do
  inventario: 6 funcoes `main_*` de descoberta (estado e pares
  descobertos — sincronas; sondar, definir ligada, esquecer par e
  limpar descobertos — assincronas).
- Sem nucleo ligado, toda funcao falha fechada: a ponte nao
  inventa aparelho nem finge lista pronta. So sai o que o nucleo
  considera publico na rede local (identificador, nome,
  plataforma, porta, versao e origem observada).
- Identificador fora do formato (digitos, 6 a 12) e recusado antes
  de tocar no nucleo; desligar delega ao nucleo, que para de
  sondar e de responder.
- Validado com o nucleo e o transporte falsos reais do modulo de
  descoberta: sondagem por difusao pela ponte, anuncio registrado
  aparecendo na lista, esquecer/limpar, desligada falhando fechada
  e caminhos sincrono/assincrono trocados recusados. 23
  verificacoes passaram.

## Pares recentes e favoritos na ponte

Arquivo: `vd_ponte_pares.py` (original, sem dependencias alem do
nucleo `vd_pares` do transporte).

- BackendPares com 7 funcoes main_* atras da PonteFFI: estado,
  recentes e favoritos (com busca) sincronas; registrar uso, definir
  favorito, remover do catalogo e limpar recentes assincronas.
- Sem catalogo ligado, falha fechado. Identificador validado
  (digitos, 6 a 12) antes de tocar no nucleo; so dado publico.
- Validado com CatalogoPares e PonteFFI reais: registrar uso pela
  ponte aparece nos recentes, favorito aparece nos favoritos e
  backend sem nucleo falha fechado. 21 verificacoes locais no total
  (nucleo + ponte) passaram.

## Backend ligado: proxy (grupo main)

Arquivo: `vd_ponte_proxy.py` (original, sem dependencias alem do
nucleo `vd_proxy` do transporte).

- BackendProxy com 7 funcoes main_* atras da PonteFFI: estado e
  visao sincronas; definir proxy, definir/limpar senha, limpar
  tudo e testar assincronas.
- Sem nucleo ligado, falha fechado. A senha so entra pela funcao
  propria, fica so na memoria do nucleo e nunca volta nas
  respostas (so tem_senha); passar senha junto de
  main_definir_proxy e recusado antes de tocar no nucleo.
- O teste delega a sonda injetavel do nucleo; sem sonda, falha
  fechado (sem_sonda), nunca um ok inventado.
- Validado com ConfigProxy e PonteFFI reais: definir pela ponte
  com porta padrao do tipo, senha fora da auditoria da ponte,
  caminhos trocados recusados e backend sem nucleo fechado.
  33 verificacoes locais no total (nucleo + ponte) passaram.

## Backend ligado: servidor de API (grupo main)

Arquivo: `vd_ponte_api.py` (original, sem dependencias alem do
nucleo `vd_servidor_api` do transporte).

- BackendApi com 9 funcoes main_* atras da PonteFFI: estado e
  visao sincronas; definir, definir/limpar token, iniciar, parar,
  limpar e testar assincronas.
- Sem nucleo ligado, falha fechado. O token so entra pela funcao
  propria, fica so na memoria do nucleo e nunca volta nas
  respostas (so tem_token); passar token junto de
  main_definir_api e recusado antes de tocar no nucleo.
- Iniciar/testar delegam ao executor/sonda injetaveis do nucleo;
  sem eles, falha fechada, nunca um ok inventado.
- Validado com ServidorApi e PonteFFI reais: 21 verificacoes
  locais no total (nucleo + ponte) passaram.

## Transporte de eventos em tempo real

Arquivo: `vd_ponte_eventos.py` (original, sem dependencias alem
da biblioteca padrao e da propria ponte).

- `TransporteEventos` soma a entrega por empurrao sobre a fila
  com cursor da `PonteFFI`, sem trocar a fila: `publicar()` delega
  a ponte (que redige segredos) e entrega a copia redigida na hora
  aos assinantes; quem nao assina segue lendo por cursor.
- Assinatura com filtro por tipos e por sessao, e `replay_desde`
  entregando o atrasado do cursor antes do ao vivo (retomada no
  espirito do Last-Event-ID). `aguardar()` e a espera longa sobre
  a fila: acorda na publicacao feita por este transporte ou devolve
  vazia ao vencer o prazo, no mesmo formato de `ler_eventos()`.
- Entrega isolada: assinante que levanta excecao nao derruba o
  publicador nem os outros; erros seguidos contam e, no teto
  (padrao 3), a assinatura e cancelada sozinha. Tipo/filtro com
  cara de segredo recusado; sem ponte ou fechado, falha fechado.
- Validado com a `PonteFFI` real: empurrao, filtros, replay,
  redacao de senha na entrega, isolamento e auto-cancelamento por
  erro, espera longa acordando e vencendo. 28 verificacoes locais
  passaram.

## O que falta

- Das funcoes main da especificacao, nao resta nenhuma: pares
  recentes/favoritos, descoberta LAN, proxy e servidor de API
  foram ligados (secoes acima). A grade de permissoes do CM ja
  foi ligada.
- ~~Transporte de eventos em tempo real pra tela~~: feito
  (ciclo de 20/12/2026 17:42, `vd_ponte_eventos.py`): empurrao
  pros assinantes sobre a mesma fila com cursor, replay desde o
  cursor e espera longa; a fila por cursor segue como retomada.
- Geração dos vínculos Dart/Rust equivalentes quando a interface
  recriada consumir esta fronteira.

## Teste

Validado localmente antes de subir, com backend falso: inventário e
grupos, registro duplicado recusado, função não registrada, caminho
síncrono/assíncrono trocado, tarefa com resultado, sessão aberta e
fechada falhando fechada, eventos por cursor e por sessão com aviso
de recomeço, e auditoria com a senha mascarada sem vazar o valor.
18 verificações passaram.

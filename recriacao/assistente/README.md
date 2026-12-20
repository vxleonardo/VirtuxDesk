# Assistente de IA: módulo de configuração e controle

Primeira peça do projeto de **recriação** do Virtux Desk, escrita do zero
pelo método entender e recriar: estuda-se como a função se comporta e
escreve-se código novo, sem copiar o código de nenhum outro projeto.

Este módulo é a parte do **prestador**: é ele quem liga o assistente, escolhe
o modelo, guarda a própria chave de API e pede as tarefas durante a sessão
de acesso remoto. O cliente atendido não usa nada disto.

## Arquivos

| Arquivo | O que faz |
| --- | --- |
| `vd_assistente_config.py` | Configuração do assistente: ligar e desligar, modelo, modo, voz, escopo de captura, e a chave de API em arquivo separado. |
| `vd_assistente.py` | Controlador: recebe o pedido, registra tudo em log com data e hora, responde o estado e interrompe quando o prestador retoma o controle. |
| `vd_assistente_painel.py` | Ponte do painel: visão segura pra tela, prontidão em linguagem simples e edição validada da configuração, com voz em pt-BR. A chave só entra e só sai mascarada. |
| `vd_assistente_ponte.py` | Ponte com o painel do app: estado em linguagem simples (desligado, incompleto, pronto, executando), log ao vivo por cursor (só linhas novas a cada leitura, com aviso se o arquivo recomeçou), pedido por texto e pedido por voz já transcrito em pt-BR pelo mesmo caminho, e parar delegado ao controlador. Nenhum retorno traz a chave: o estado vem da visão segura e as linhas de log passam por redação defensiva da chave. |
| `vd_assistente_teste.py` | Teste de conexão do painel: checa modelo e chave no lugar (local, sem sair da máquina), com a chave só mascarada no resultado; com sondagem injetável do provedor, classifica a resposta em linguagem simples (confirmada, chave recusada, modelo não achado, limite, provedor com problema, sem rede) e nunca deixa a chave aparecer em resultado ou erro. |
| `vd_assistente_perfil.py` | Exportar e importar as preferências do assistente num arquivo só, sem a chave: exportar só leva as preferências e a marca de que havia chave na origem; importar valida tudo, recusa arquivo com qualquer campo de segredo ou campo desconhecido e nunca apaga nem troca a chave guardada na máquina de destino. |
| `vd_assistente_diagnostico.py` | Diagnóstico seguro pro suporte: junta visão segura, prontidão, avisos e últimas linhas do log (com a chave trocada pela máscara) num pacote local, sem rede e sem a chave crua em nenhum campo; salvar grava `assistente-diagnostico.json` no diretório de dados do usuário. |
| `vd_assistente_modelos.py` | Catálogo local de fornecedores do assistente: lista pro painel escolher fornecedor sem digitar o formato na mão, análise de fornecedor:modelo com avisos simples (personalizado é aviso, nunca bloqueio) e conferência cruzada com a chave guardada; nenhum nome de modelo fica fixado no código. |
| `vd_assistente_historico.py` | Histórico local de ações do assistente: registra pedido, confirmação, parada, teste, voz e erro em linhas JSON no diretório de dados do usuário, com a chave trocada pela máscara antes de gravar; listar com filtro por tipo, resumo com totais e limpar devolvendo quantas linhas saíram. Linha quebrada no arquivo é ignorada na leitura. |
| `vd_assistente_resumo.py` | Resumo de sessão do assistente: junta o histórico local e a configuração numa visão curta e em texto simples em português pra colar no chamado, com período, totais por tipo e últimas ações; chave só mascarada e detalhe com a chave redigido; salvar grava `assistente-resumo.txt` no diretório de dados do usuário. |
| `vd_assistente_prontidao.py` | Prontidão do assistente: avalia ligado, modelo no formato, chave presente (só sim/não), modo, voz e escopo, e grava `assistente-prontidao.json` no diretório de dados do usuário, sem nenhum segredo; carregar recusa arquivo com campo de segredo. |
| `vd_assistente_limites.py` | Limites de uso do assistente: teto de pedidos por dia e por sessão guardados no diretório de dados do usuário (0 = sem limite), contagem que vira sozinha quando o dia muda e zera ao encerrar a sessão; `pode_pedir()` só consulta e `registrar_pedido()` conta se couber e recusa sem contar se passar do teto, sempre em linguagem simples e sem tocar na chave. |
| `vd_assistente_atalhos.py` | Atalhos de pedido do painel: catálogo local de tarefas comuns já prontas (gerenciador de tarefas, logs, disco, rede, impressoras) mais atalhos próprios do prestador guardados no diretório de dados do usuário; `montar()` só devolve o texto do pedido pro caminho normal da ponte, marca quem mexe na máquina com requer confirmação e recusa variável faltando, valor desconhecido ou valor com a chave. |
| `vd_assistente_limpeza.py` | Limpeza de dados locais do assistente: inventário por categoria (histórico, fila, logs, pacotes salvos e uso) que só mede tamanho e quantidade, sem ler conteúdo; apagar exige a confirmação exata APAGAR, a chave de API só sai sozinha separada das outras categorias e a configuração comum nunca é apagada. |
| `vd_assistente_exportacao.py` | Exportação de auditoria do assistente: recorte do histórico local por período e tipo em CSV ou JSON pronto pra anexar ao chamado, com a chave recusada se aparecer no texto final; salvar grava `assistente-auditoria.csv`/`assistente-auditoria.json` no diretório de dados do usuário. |
| `vd_assistente_fila.py` | Fila local de pedidos pendentes do assistente: guarda pedido de texto, voz ou atalho que ainda não pôde entrar na ponte, em ordem de chegada, com prazo que vence sozinho (padrão 15 minutos); `proximo()` só espia, `atender_proximo()` retira pra ponte executar pelo caminho normal, cancelar e limpar; pedido com a chave é recusado e o texto guardado sai com a chave mascarada. |
| `vd_assistente_privacidade.py` | Privacidade do assistente: confere o que sairia pro provedor e acha CPF, cartão, chave de API e senha no texto; pela política do painel bloqueia (padrão) ou mascara antes do envio, e o envio pede o consentimento desta sessão, que acaba junto com ela; a política fica no diretório de dados do usuário e o módulo nunca guarda a chave. |
| `vd_assistente_modos.py` | Modos de trabalho do assistente: orientar (só conversa, padrão), diagnosticar (lê a tela sem mexer) e resolver (age pelo caminho normal, com confirmação nas ações sem volta); escolha guardada no diretório de dados do usuário, fora do repo, e o módulo nunca lê a chave. |
| `vd_assistente_voz.py` | Modo de voz do prestador (apertar pra falar): escuta só com voz ligada e sessão ativa, transcrição pt-BR vira pedido candidato sem executar, confirmar entrega à ponte pelo mesmo caminho do texto, cancelar/parar descartam, escuta e candidato expiram sozinhos e transcrição com a chave é recusada. |
| `vd_assistente_notas.py` | Notas de sessão do assistente: o prestador anota durante o atendimento o que importa daquela sessão e revisa no fim, em texto simples pro chamado; notas em linhas JSON no diretório de dados do usuário, fora do repo, com teto de tamanho e recusa de texto com cara de segredo; listar por sessão, texto da sessão, limpar só aquela sessão e resumo com totais. |
| `vd_assistente_reserva.py` | Modelo de reserva do assistente: fila local de até 3 modelos de reserva na ordem do prestador, no diretório de dados do usuário, fora do repo; troca só sugerida em falha passageira (limite 429, erro 5xx, demora, sem rede), nunca em chave recusada ou modelo não achado; reserva que falhou fica em espera (padrão 5 minutos) e é pulada; quem confirma a troca é o prestador, o módulo nunca chama o provedor nem lê a chave. |
| `vd_assistente_alertas.py` | Central de alertas do painel: junta achados de prontidão, limites, fila e pendências num lugar só, com identificador estável (o mesmo achado não duplica), estado novo/reconhecido/resolvido com histórico, reabertura automática quando um achado resolvido volta, resumo com abertos e novos nas últimas 24 horas; estado em `assistente-alertas.json` no diretório de dados do usuário e texto com cara de segredo recusado. |
| `vd_assistente_inatividade.py` | Parada por inatividade do assistente: politica local (ligada ou desligada, 5 a 480 minutos sem atividade, padrao 30, aviso 1 a 10 minutos antes, padrao 2) guardada no diretorio de dados do usuario, fora do repo; atividade de pedido, voz, confirmacao, acao e tela zera o relogio, `estado()` so consulta com aviso e parada em linguagem simples e `consumir_parada()` fecha a sessao uma unica vez pro painel mandar parar; sem sessao aberta nada para e o modulo nunca le a chave. |
| `vd_assistente_passagem.py` | Passagem de atendimento entre prestadores: registro local endereçado ao próximo prestador com contexto da sessão (teto de 1000 caracteres), estados pendente/aceita/recusada/concluida com transições fechadas, recusa só com motivo, texto simples pro chamado e resumo por estado; fica no diretório de dados do usuário, fora do repo, recusa texto com cara de segredo e nunca lê a chave. |
| `vd_assistente_avaliacao.py` | Avaliação das respostas do assistente: o prestador marca cada resposta com bom ou ruim num toque, voto ruim pede um motivo da lista (errada, não entendeu, ação errada, demora, incompleta, outro), uma avaliação por referência com troca de voto descartando o motivo antigo, resumo por modelo com fração de boas e contagem de motivos; fica no diretório de dados do usuário, fora do repo, recusa comentário com cara de segredo e nunca lê a chave. |
| `vd_assistente_companheiro.py` | Processo companheiro: recebe o pedido e o quadro já recortado, valida que o quadro é só da janela da sessão (pid reutilizado ou outra janela param tudo), descarta quadro com campo de senha, passa cada comando pelo portão (irreversível só com confirmação do prestador) e para na hora com `parar()`, retomada de controle ou Esc duas vezes. Executor padrão é dry-run. |
| `vd_assistente_fechamento.py` | Fechamento da sessao do assistente: lista curta de conferencia do fim do atendimento (resumo, notas, pendencias, passagem, consentimento encerrado e desconexao), obrigatorios bloqueiam e opcionais so avisam, `pode_fechar()` so consulta e o estado fica em `assistente-fechamento.json` no diretorio de dados do usuario, fora do repo; o modulo nunca le a chave. |
| `vd_assistente_retorno.py` | Retorno agendado do assistente: lembrete local de conferir de novo depois do atendimento, com prazo de 1 a 720 horas, vencido aparecendo sozinho, adiar (ate 10 vezes), concluir e cancelar; fica em `assistente-retorno.json` no diretorio de dados do usuario, fora do repo, recusa texto com cara de segredo e o modulo nunca le a chave nem manda mensagem. |
| `vd_assistente_bloqueios.py` | Lista de bloqueios do assistente: 6 regras de fabrica que nao desligam nem se removem (formatar/apagar dados, desligar antivirus/firewall/Defender, trocar a senha de outra pessoa, mexer com dinheiro, instalar programa desconhecido), conferidas em codigo antes de qualquer pedido sair, sem depender do prompt nem do modelo; o prestador soma bloqueios proprios (ate 50) em `assistente-bloqueios.json` no diretorio de dados do usuario, fora do repo, e so remove os proprios; recusa termo com cara de segredo e o modulo nunca le a chave. |
| `vd_assistente_revisao.py` | Revisao do plano do assistente: plano passo a passo (ate 20 passos, risco leitura/acao/irreversivel por passo) que o prestador aprova, edita ou rejeita um a um antes de executar; passo editado volta pra pendente, rejeitado trava a liberacao, lote automatico so pros passos de leitura, plano vencido (padrao 30 min) nao libera e `liberar()` so sai com tudo aprovado; estado em `assistente-revisao.json` no diretorio de dados do usuario, fora do repo, recusa texto com cara de segredo e o modulo nunca le a chave. |
| `vd_assistente_conversa.py` | Conversa da sessao do assistente: trocas prestador/assistente por sessao no diretorio de dados do usuario, fora do repo, com teto de trocas (padrao 60) e de caracteres (padrao 20000); ao passar do teto saem as nao fixadas mais antigas, fato fixado pelo prestador nunca sai sozinho, `contexto()` monta as fixadas primeiro e encerrar a sessao apaga a conversa dela; texto com cara de segredo recusado e o modulo nunca le a chave. |
| `vd_assistente_backup.py` | Copia de seguranca local dos dados do assistente: junta os arquivos `assistente-*` da maquina do prestador num pacote unico em `assistente-backups/`, com manifesto e soma de conferencia por arquivo, teto de 10 pacotes; arquivo com cara de segredo no nome ou no conteudo e pulado com aviso e a chave nunca entra; restaurar exige confirmacao, confere a soma antes de gravar e nunca toca na configuracao comum. |

## Configuração

Campos, nos mesmos moldes da configuração que o lançador atual já espera:

| Campo | Valores | Padrão |
| --- | --- | --- |
| `enabled` | `true` ou `false` | `false` |
| `model` | texto no formato `vendor:modelo` | vazio |
| `mode` | `dry-run` ou `ativo` | `dry-run` |
| `voice_enabled` | `true` ou `false` | `false` |
| `capture_scope` | `session-window` ou `full-screen` | `session-window` |
| `log_file` | nome do arquivo de log | `assistente.log` |

Os arquivos ficam no **diretório de dados do usuário**, nunca no
repositório:

- Windows: `%APPDATA%\VirtuxDesk`
- macOS: `~/Library/Application Support/VirtuxDesk`
- Linux: `$XDG_DATA_HOME/VirtuxDesk` ou `~/.local/share/VirtuxDesk`
- A variável `VIRTUX_DESK_DATA_DIR` troca o diretório, útil em teste.

Dentro dele: `assistente-config.json` com as preferências e
`assistente-chave.json` só com a chave de API, em arquivo separado e com
permissão restrita onde o sistema permite. A chave nunca entra na
configuração comum, nunca aparece no log e na tela só aparece mascarada,
com os 4 últimos caracteres.

## Como se usa

```python
from vd_assistente_config import ConfigAssistente
from vd_assistente import ControladorAssistente

config = ConfigAssistente.carregar()
config.enabled = True
config.model = "vendor:modelo-escolhido"
config.salvar()

controle = ControladorAssistente(config)
print(controle.status())
print(controle.ativar("abre o navegador e entra no site da Virtux"))
print(controle.parar())
```

## Estado atual

O controlador roda em **dry-run**: recebe o pedido, anota no log cada ação
que executaria e não toca em nada na máquina do cliente. Pedir ativação com
`mode` em `ativo` devolve recusa registrada no log, porque a execução real
ainda não está ligada.

## O que falta

Pra ligar no motor real de IA, falta:

1. Um executor real de cliques e digitação ligado ao companheiro
   (`vd_assistente_companheiro.py` já recebe o pedido, valida o quadro
   da sessão, aplica o portão de confirmação e a parada total; o
   executor padrão dele ainda é dry-run).
2. A trava de supervisão: mexer o mouse ou o teclado tem que chamar o
   `parar()` na hora, sem depender de botão.
3. O recorte técnico do `capture_scope`: hoje o escopo é regra declarada;
   falta limitar a captura à janela da sessão de fato.

Pra ligar no app do Virtux Desk:

1. Ligar a tela do app na superfície da ponte (`vd_assistente_ponte.py`):
   estado, log ao vivo por cursor, ativar/parar e voz já estão delegados
   e testados aqui; falta só a tela em Flutter chamar essa superfície.
2. O modo de voz (`vd_assistente_voz.py`) já decide escuta, candidato e confirmação aqui; falta a tela ligar o apertar pra falar nele e o reconhecedor de fala do sistema entregar a transcrição.
3. A configuração segue no painel (`vd_assistente_painel.py`), que lê e
   grava no diretório de dados do usuário e mostra a visão segura.
4. O diagnóstico (`vd_assistente_diagnostico.py`) já junta o pacote seguro pro suporte; falta a tela chamar o `salvar()` e anexar o arquivo gerado.
5. O perfil (`vd_assistente_perfil.py`) já exporta e importa as preferências sem a chave; falta a tela chamar o `salvar()` e o `importar_arquivo()` nos botões de exportar e importar do painel.
6. O teste de conexão (`vd_assistente_teste.py`) já confere a parte local
   e classifica a resposta do provedor com sondagem injetável; falta a
   tela chamar o `testar()` e o motor ligar a sondagem real do provedor
   escolhido.
7. O histórico (`vd_assistente_historico.py`) já registra e resume as ações localmente, sem a chave; falta a tela chamar o `registrar()` nos pontos de pedido, confirmação e parada e mostrar o `listar()`.
8. O catálogo (`vd_assistente_modelos.py`) já lista os fornecedores e analisa o modelo escolhido; falta a tela montar a escolha a partir dele e mostrar os avisos do `conferir_com_chave()`.
9. Os limites (`vd_assistente_limites.py`) já guardam os tetos e contam os pedidos localmente; falta a tela editar os tetos no painel, chamar o `registrar_pedido()` antes de cada pedido e mostrar o motivo quando ele recusar.
10. O resumo (`vd_assistente_resumo.py`) já monta o texto da sessão a partir do histórico local, sem a chave; falta a tela chamar o `texto()`/`salvar()` e mostrar o resumo no fim do atendimento.
11. A prontidão (`vd_assistente_prontidao.py`) já avalia e grava o retrato sem segredos; falta a tela mostrar os problemas dela e o comando de diagnóstico ler o arquivo.
12. Os atalhos (`vd_assistente_atalhos.py`) já listam as tarefas prontas e montam o texto do pedido; falta a tela mostrar a lista no painel e mandar o `montar()` pra ponte quando o prestador escolher um.
13. A limpeza (`vd_assistente_limpeza.py`) já mede e apaga os dados locais por categoria, com confirmação e sem tocar na configuração; falta a tela mostrar o `inventario()` no painel e chamar o `apagar()` com a confirmação do prestador.
14. A fila (`vd_assistente_fila.py`) já guarda os pedidos pendentes localmente, com prazo e sem a chave; falta a tela mostrar a fila no painel e chamar o `atender_proximo()` pra ponte quando o assistente liberar.
15. A exportação (`vd_assistente_exportacao.py`) já monta a auditoria em CSV/JSON a partir do histórico local, sem a chave; falta a tela chamar o `salvar()` no botão de exportar do painel e anexar o arquivo ao chamado.
16. Os modos de trabalho (`vd_assistente_modos.py`) já guardam a escolha orientar/diagnosticar/resolver fora do repo e respondem `pode()` por ação; falta a tela mostrar a escolha no painel e a ponte consultar o `pode()` antes de ler a tela ou executar.
17. A privacidade (`vd_assistente_privacidade.py`) já confere o conteúdo, bloqueia ou mascara o sensível e pede o consentimento da sessão; falta a tela mostrar a política no painel e a ponte chamar o `pode_enviar()` antes de mandar qualquer texto ou leitura de tela pro provedor.
18. As notas (`vd_assistente_notas.py`) já guardam as anotações da sessão localmente, por sessão e sem segredo; falta a tela mostrar o campo de nota durante o atendimento e o `texto_da_sessao()` no fim, junto do resumo.
19. As pendências (`vd_assistente_pendencias.py`) já guardam os próximos passos por sessão localmente, com prioridade e concluir/reabrir, sem segredo; falta a tela mostrar a lista no fim do atendimento e o `texto_da_sessao()` junto do resumo.
20. Os alertas (`vd_assistente_alertas.py`) já juntam os achados das fontes e guardam estado e histórico localmente, sem segredo; falta a tela mostrar a lista e o `resumo()` no painel e chamar o `reconhecer()`/`resolver()` nos botões de cada alerta.
21. A reserva (`vd_assistente_reserva.py`) já guarda a fila de modelos de reserva e sugere a troca em falha passageira, sem ler a chave; falta a tela editar a fila no painel e chamar o `escolher()` quando o teste ou o motor devolver falha do provedor.
22. A inatividade (`vd_assistente_inatividade.py`) ja guarda a politica e decide aviso e parada por tempo sem atividade, sem ler a chave; falta a tela editar a politica no painel, a ponte registrar atividade em cada pedido, voz, confirmacao e acao, e chamar o `consumir_parada()` pra parar o controlador quando ele devolver verdadeiro.
23. A passagem (`vd_assistente_passagem.py`) já guarda a troca de atendimento entre prestadores localmente, com contexto, aceite, recusa com motivo e conclusão, sem segredo; falta a tela montar a passagem no fim do atendimento a partir das notas e pendências e mostrar as pendentes de quem entra no painel.
24. A avaliação (`vd_assistente_avaliacao.py`) já guarda os votos bom/ruim por resposta localmente, com motivo no voto ruim e resumo por modelo, sem segredo; falta a tela mostrar os botões de avaliar em cada resposta do painel e o `resumo_por_modelo()` na área do modelo.

25. O custo (`vd_assistente_custo.py`) já guarda os preços cadastrados pelo prestador e o uso por pedido localmente, estima o custo do mês por modelo e responde `pode_pedir()`/`nivel()` contra o teto mensal, sem ler a chave e sem preço fixo no código; falta a tela editar preços e teto no painel, registrar o uso a cada resposta do provedor e mostrar o `resumo()`/`texto_simples()` na área do modelo.

26. A retencao (`vd_assistente_retencao.py`) ja guarda o prazo local dos dados do assistente (padrao 30 dias, faixa 7 a 365, 0 = pra sempre) e apaga na varredura so os arquivos `assistente-*` vencidos, nunca a configuracao, a chave nem a propria politica, sem ler a chave; falta a tela editar o prazo no painel e chamar o `limpar()` na abertura.

27. O horario (`vd_assistente_horario.py`) ja guarda a janela local de uso permitido do assistente (ate 10 janelas por dia da semana e faixa de hora, janela que cruza a meia-noite vale, politica desligada por padrao) no diretorio de dados do usuario, fora do repo, e responde `pode_usar()` com motivo simples e `proximo_inicio()`, sem ler a chave; falta a tela editar as janelas no painel e a ponte consultar o `pode_usar()` antes de cada pedido.

28. A base de conhecimento (`vd_assistente_conhecimento.py`) já guarda os trechos de solução do prestador localmente, com busca sem depender de acento, contexto montado com teto e contagem de usos, sem segredo; falta a tela mostrar a busca no painel, mandar o `montar_contexto()` junto do pedido e chamar o `registrar_uso()` nos trechos aproveitados.

29. O consentimento (`vd_assistente_consentimento.py`) já guarda o portão do cliente no diretorio de dados do usuario, fora do repo: motivo (ou chamado) obrigatorio registrado antes do pedido, aceite ou recusa explicitos (recusa encerra, sem desvio), pedido que expira em 1 a 60 min sem resposta, aceite com teto de 12 h, revogacao a qualquer momento valendo na hora e `pode_agir()` so de consulta, sem ler a chave; falta a tela mostrar o pedido pro cliente na sessao, a ponte consultar o `pode_agir()` antes de qualquer leitura de tela ou acao e chamar o `revogar()` no parar do cliente.

30. A copia de seguranca (`vd_assistente_backup.py`) ja junta os dados locais do assistente num pacote unico com manifesto e soma de conferencia, sem a chave e sem arquivo com cara de segredo, com teto de 10 pacotes, e restaura com confirmacao conferindo a soma de cada arquivo e sem tocar na configuracao comum; falta a tela chamar o `criar()`/`restaurar()` nos botoes do painel e mostrar o `listar()`.

31. O pre-voo (`vd_assistente_prevoo.py`) ja junta as conferencias locais antes do primeiro pedido (ligado, modelo, chave presente, consentimento, horario, limites, custo e sessao) num retrato unico que separa bloqueio de aviso, com fontes injetaveis, `pode_iniciar()` so de consulta e o ultimo retrato guardado fora do repo, sem ler a chave; falta a tela mostrar o retrato no painel antes de liberar o primeiro pedido e ligar as fontes nos modulos correspondentes.

32. O fechamento (`vd_assistente_fechamento.py`) ja guarda a lista de conferencia do fim da sessao localmente, com obrigatorios bloqueando e a passagem como aviso, sem segredo; falta a tela mostrar a lista no fim do atendimento, chamar o `fechar()` so depois do resumo, das notas e da desconexao, e ligar cada `marcar()` nos modulos correspondentes.

33. O retorno (`vd_assistente_retorno.py`) ja guarda os lembretes de conferir de novo depois do atendimento localmente, com prazo, vencido, adiar, concluir e cancelar, sem segredo; falta a tela mostrar os vencidos e os proximos no painel, chamar o `agendar()` no fechamento quando o prestador marcar retorno e o `concluir()` quando ele conferir.

34. Os bloqueios (`vd_assistente_bloqueios.py`) ja guardam as regras de fabrica que o assistente nunca pode fazer e os bloqueios proprios do prestador localmente, sem segredo; falta a tela mostrar a lista no painel (fabrica como somente leitura, proprios editaveis) e a ponte chamar o `verificar()` antes de mandar qualquer pedido pro motor.

35. A revisao (`vd_assistente_revisao.py`) ja guarda o plano passo a passo do assistente localmente, com aprovacao, edicao (que volta pra pendente) e rejeicao por passo, lote so pros passos de leitura, prazo de validade e liberacao so com tudo aprovado, sem segredo; falta a tela mostrar o plano no painel antes de executar, chamar o `liberar()` como portao da ponte e o `aprovar()`/`editar()`/`rejeitar()` nos botoes de cada passo.

36. Os sinais (`vd_assistente_sinais.py`) ja guardam os limiares locais (CPU/memoria 90%, disco livre 10%, bateria 20%, latencia 300 ms) e o historico curto das amostras do aparelho atendido (maximo 120 por sessao) no diretorio de dados do usuario, fora do repo, com alerta pela media da janela (padrao 5) e nunca lendo a chave; falta a tela mostrar o `estado()` no painel da sessao e o motor registrar as amostras que ja mede a cada intervalo.

37. A conversa (`vd_assistente_conversa.py`) ja guarda as trocas de cada sessao localmente, com teto de trocas e de caracteres, fatos fixados que nunca saem sozinhos e limpeza ao encerrar, sem segredo; falta a tela mostrar a conversa no painel da sessao, a ponte montar o pedido com o `contexto()` e chamar o `fixar()` no botao de fixar fato.

38. Os roteiros (`vd_assistente_roteiros.py`) ja guardam as receitas que funcionaram localmente, com titulo, problema e ate 20 passos ordenados (passo pode pedir confirmacao), busca sem acento/caixa, usos contados a parte e `montar()` que so devolve o texto pro caminho normal da ponte, sem executar nada e sem segredo; falta a tela listar os roteiros no painel, chamar o `montar()` no botao de usar e o `registrar_uso()` quando o prestador confirmar o envio.

39. As respostas (`vd_assistente_respostas.py`) ja guardam as preferencias de resposta do prestador localmente (detalhe curto/normal/detalhado, idioma pt-BR/en/es, listar passos, explicar antes de agir, mostrar incerteza, teto de 200 a 8000 caracteres e instrucao extra de ate 300 caracteres sem segredo) no diretorio de dados do usuario, fora do repo, e montam com `instrucao()` o texto curto que a ponte anexa ao pedido, sem chamar o provedor e sem ler a chave; falta a tela editar as preferencias no painel e a ponte anexar a `instrucao()` a cada pedido.

40. A supervisao (`vd_assistente_supervisao.py`) ja guarda a trava de retomada localmente: ligada por padrao, atividade humana de mouse, teclado ou toque (do prestador ou do cliente) para o assistente na hora pelo `ao_parar`, entrada com a marca do proprio assistente e eco dentro da carencia (padrao 300 ms) nao contam, entrada injetada por outra ferramenta sem a marca vale como humana, e depois da retomada o assistente so volta com `liberar_apos_nova_observacao()`; falta a tela mostrar o estado no painel da sessao e o motor de entrada chamar o `registrar_evento()` e o `registrar_acao_assistente()` a cada movimento.

41. A auditoria (`vd_assistente_auditoria.py`) ja guarda a politica local do registro de eventos do assistente no diretorio de dados do usuario, fora do repo: ligado ou desligado, 8 categorias conhecidas ligaveis uma a uma (categoria desconhecida nao entra, falha fechada) e retencao de 1 a 365 dias com padrao 90; `deve_registrar()` so consulta, `filtrar()`/`limpar_vencidos()` tiram linha vencida, de categoria desligada ou invalida, e o modulo nunca le a chave nem grava evento; falta a tela editar a politica no painel e o historico consultar o `deve_registrar()` antes de gravar cada linha.

42. O contexto minimo (`vd_assistente_contexto.py`) ja guarda a politica local de contexto no diretorio de dados do usuario, fora do repo: nenhuma categoria liberada por padrao, coleta so sob pedido e so de categoria liberada, categorias proibidas fixas (teclas digitadas, documentos, area de transferencia) que nem na mao liberam, validade de 1 a 30 minutos por coleta (padrao 5) e limpeza das coletas ao encerrar a sessao, sem segredo e sem ler a chave; falta a tela editar as liberacoes no painel, o motor chamar o `registrar_coleta()` quando o prestador pedir e a ponte montar o pedido so com o `montar_contexto()` vigente.
| `vd_assistente_orcamento.py` | Orcamento de creditos do assistente: teto mensal local do prestador (0 = sem limite), custo em creditos por sessao contada uma unica vez, uso que vira sozinho na troca do mes e alerta perto do teto; decisao so consulta e registro conta se couber; uso no diretorio de dados do usuario, fora do repo, e o modulo nunca chama o provedor nem le a chave. |
| `vd_assistente_captura.py` | Politica de captura do assistente: escala (25/50/75/100), intervalo minimo entre capturas, teto por pedido, borrar areas sensiveis e somente a janela da sessao; decisao so consulta e registro conta se couber; politica no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave nem captura de verdade. |

44. O orcamento (`vd_assistente_orcamento.py`) ja guarda o teto mensal de creditos do assistente localmente (0 = sem limite, padrao 100, custo padrao 1 por sessao), com cada sessao contada uma unica vez no mes, virada automatica na troca do mes, alerta ao passar de 80% do teto e `pode_usar()` que so consulta; falta a tela mostrar o `visao()` no painel e a ponte chamar o `registrar_uso()` quando a sessao com assistente comecar.
| `vd_assistente_pausas.py` | Pausas do prestador: pausa temporaria de pedidos novos (5 a 480 min, padrao 30) com motivo opcional, prorrogar e encerrar; parar nunca e bloqueado; pausa vence sozinha; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

45. As pausas (`vd_assistente_pausas.py`) ja guardam a pausa local do prestador no diretorio de dados do usuario, fora do repo: duracao de 5 a 480 minutos, motivo opcional sem segredo, `pode_pedir()` so consulta e o tipo parar segue sempre liberado; falta a tela ligar a pausa no painel e a ponte consultar o `pode_pedir()` antes de aceitar pedido novo.

46. A duracao maxima (`vd_assistente_duracao.py`) ja guarda o teto de tempo corrido da sessao do assistente no diretorio de dados do usuario, fora do repo: ligado por padrao, 15 a 2880 min (padrao 480), aviso de 1 a 60 min antes (padrao 10, sempre menor que o teto), estados sem sessao/dentro do teto/avisando/vencida, `pode_continuar()` so consulta e `consumir_encerramento()` fecha uma unica vez contando o total; diferente da inatividade, mede o relogio desde o inicio, com ou sem atividade; segredo recusado e o modulo nunca le a chave; falta a tela editar a politica no painel e a ponte consultar o `pode_continuar()` durante a sessao.
| `vd_assistente_duracao.py` | Duracao maxima da sessao do assistente: teto local de tempo corrido (15 a 2880 min), aviso antes de vencer e encerramento consumido uma unica vez; politica no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

47. Os avisos (`vd_assistente_avisos.py`) ja guardam a politica local de avisos do assistente ao prestador no diretorio de dados do usuario, fora do repo: ligado ou desligado, som ligado ou desligado, 6 eventos ligaveis um a um (precisa_confirmacao, concluiu_pedido, parou, erro, aviso_de_teto, sessao_encerrada; desconhecido recusado, falha fechada), agrupamento de repetidos do mesmo evento de 0 a 300 s (padrao 30), `deve_avisar()` so consulta e `registrar_aviso()` conta uma unica vez por janela; segredo recusado e o modulo nunca le a chave nem mostra aviso de verdade, so decide; falta a tela editar a politica no painel e a ponte chamar o `registrar_aviso()` nos eventos da sessao.
| `vd_assistente_avisos.py` | Avisos do assistente ao prestador: politica local por evento (6 eventos), som e agrupamento de repetidos (0 a 300 s); decisao so consulta e registro conta por janela; politica no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

48. A troca segura de modelo (`vd_assistente_troca.py`) ja guarda a troca do modelo do assistente em duas etapas no diretorio de dados do usuario, fora do repo: propor nao troca nada, a troca fica pendente com prazo de 5 a 240 minutos (padrao 60) e vence sozinha, so confirma com um teste registrado como ok depois da proposta (teste falho bloqueia), cancelar nao troca nada e, depois de confirmar, da pra desfazer uma vez e voltar pro modelo anterior; texto com cara de segredo e recusado e o modulo nunca le a chave nem chama o provedor; falta a tela propor a troca no painel, chamar o teste que ja existe e so confirmar pelo `confirmar()` desta guarda.
| `vd_assistente_troca.py` | Troca segura de modelo: proposta pendente com prazo, confirmacao so com teste ok, cancelar sem trocar e desfazer uma vez pro modelo anterior; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

49. As novas tentativas (`vd_assistente_tentativas.py`) ja guardam a politica local de repetir pedido ao provedor no diretorio de dados do usuario, fora do repo: no maximo 1 a 5 tentativas por pedido (padrao 3), espera que comeca na base (1 a 30 s, padrao 2), dobra ate o teto (ate 120 s, padrao 30) com jitter completo, orcamento total de espera de 10 a 300 s (padrao 90) e Retry-After do provedor respeitado quando maior; so repete falha passageira (429 por limite, 5xx, 529, timeout, sem rede, nas categorias do teste ou no status), nunca 401, 403, 404, pedido invalido ou falta de cota, e falha desconhecida fecha fechado; `decidir()` so consulta e `registrar()` conta a decisao; o modulo nunca le a chave nem chama o provedor; falta a tela editar a politica no painel e o motor consultar o `decidir()` a cada falha antes de repetir.
| `vd_assistente_tentativas.py` | Novas tentativas ao provedor: so falha passageira repete, espera crescente com jitter, teto, orcamento total e Retry-After respeitado; politica no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave nem chama o provedor. |

50. A concorrencia (`vd_assistente_concorrencia.py`) ja guarda a trava local de sessoes simultaneas do assistente no diretorio de dados do usuario, fora do repo: maximo de 1 a 4 sessoes com assistente ao mesmo tempo (padrao 1), cada vaga com dono, inicio e batimento de 30 a 600 s (padrao 120), batimento vencido libera a vaga sozinha e conta a assumida, a mesma sessao so renova, liberar e batimento sao so do dono, `pode_iniciar()` so consulta e texto com cara de segredo e recusado; o modulo nunca le a chave nem chama o provedor; falta a tela mostrar o `estado()` no painel e a ponte chamar o `adquirir()`/`batimento()`/`liberar()` no inicio, durante e no fim de cada sessao com assistente.

51. Os aparelhos (`vd_assistente_aparelhos.py`) ja guardam a lista local de aparelhos do assistente no diretorio de dados do usuario, fora do repo: modo aberto (padrao, age em qualquer aparelho menos nos bloqueados) ou restrito (so nos permitidos), bloqueio vence permissao, teto de 200 por lista, motivo/rotulo sem segredo, `pode_agir()` so consulta e o modulo nunca le a chave nem chama o provedor; falta a tela editar as listas no painel e a ponte consultar o `pode_agir()` antes de agir em cada aparelho.
| `vd_assistente_concorrencia.py` | Concorrencia do assistente: trava local de sessoes simultaneas (1 a 4, padrao 1) com dono, batimento e expiracao; decisao so consulta e vaga so do dono; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |
| `vd_assistente_aparelhos.py` | Aparelhos do assistente: lista local de bloqueados e permitidos por aparelho (modo aberto ou restrito, bloqueio vence permissao); decisao so consulta; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

52. O foco da sessao (`vd_assistente_foco.py`) ja guarda o objetivo declarado de cada sessao no diretorio de dados do usuario, fora do repo: objetivo de 10 a 300 caracteres com 1 a 12 termos, pedido so entra quando casa com um termo do foco (sem caixa nem acento), fora do foco e recusado com o objetivo de volta, ampliar o foco e explicito e contado, sem foco definido nada entra (falha fechada), encerrar a sessao apaga o foco dela, texto com cara de segredo e recusado e o modulo nunca le a chave nem chama o provedor; falta a tela declarar o foco na abertura da sessao e a ponte consultar o `pode_pedir()` antes de aceitar cada pedido.
| `vd_assistente_foco.py` | Foco da sessao do assistente: objetivo declarado com termos, pedido fora do foco recusado e ampliacao explicita; decisao so consulta e registro conta; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

53. A integridade (`vd_assistente_integridade.py`) ja guarda um manifesto local com o resumo sha256 de cada arquivo de estado do assistente no diretorio de dados do usuario, fora do repo: `gerar_manifesto()` grava os resumos dos arquivos conhecidos (prefixo assistente-, .json/.txt/.log, teto 200), `conferir()` so aponta o que mudou, sumiu ou apareceu, sem corrigir nada sozinho, e nome com cara de segredo nunca entra no manifesto; o modulo nunca le a chave nem chama o provedor; falta a tela gerar e conferir no painel e a ponte conferir na abertura da sessao.
| `vd_assistente_integridade.py` | Integridade do assistente: manifesto sha256 dos arquivos locais de estado, conferencia que so aponta mudado/sumido/novo; manifesto no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

54. O idioma (`vd_assistente_idioma.py`) ja guarda o idioma das respostas e dos resumos do assistente no diretorio de dados do usuario, fora do repo: pt-BR de padrao (a lingua do prestador), en e es aceitos com aliases (pt, en-us, espanol), qualquer outro idioma recusado com a lista de volta, opcao explicita de seguir o sistema resolvida na consulta e caindo pro padrao quando o sistema nao e suportado, `idioma_efetivo()` so consulta e `definir()` so conta quando muda de verdade; texto com cara de segredo e recusado, arquivo com campo de segredo e ignorado na carga e o modulo nunca le a chave nem chama o provedor; falta a tela trocar o idioma no painel e a ponte usar o `idioma_efetivo()` em cada pedido e resumo.
| `vd_assistente_idioma.py` | Idioma do assistente: pt-BR padrao, en/es aceitos, seguir o sistema explicito, nao suportado recusado; decisao so consulta e troca so conta ao mudar; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

55. O portao de confianca (`vd_assistente_confianca.py`) ja guarda os limiares locais de confianca das respostas do assistente no diretorio de dados do usuario, fora do repo: agir a partir de 90% e rascunho pra confirmar a partir de 70% de padrao (faixas validadas e rascunho sempre abaixo de agir), a categoria de risco aperta o limiar de agir (acao soma 5, irreversivel soma 10, teto 99), abaixo do rascunho a decisao e escalar pra humano, `avaliar()`/`pode_agir()` so consultam e `registrar()` conta por decisao; texto com cara de segredo e recusado, arquivo com campo de segredo e ignorado na carga e o modulo nunca le a chave nem chama o provedor; falta a ponte consultar a decisao antes de executar cada pedido e a tela mostrar a faixa da resposta no painel.
| `vd_assistente_confianca.py` | Confianca do assistente: limiares locais de agir/confirmar/escalar com aperto por categoria de risco; decisao so consulta e registro conta; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

56. Os tokens (`vd_assistente_tokens.py`) ja guardam o teto local estimado de tokens do assistente no diretorio de dados do usuario, fora do repo: teto por pedido (padrao 8000, faixa 500 a 128000, 0 = sem limite) e teto por sessao (padrao 50000, faixa 1000 a 1000000, 0 = sem limite, nunca menor que o do pedido), estimativa declarada de cerca de 4 caracteres por token arredondada pra cima, alerta ao passar da fracao configurada do teto da sessao (padrao 80%, faixa 50 a 95), `avaliar()`/`pode_enviar()` so consultam, `registrar()` so conta se couber e recusado conta a parte, `encerrar_sessao()` zera o uso e conta a sessao; texto com cara de segredo e recusado, arquivo com campo de segredo e ignorado na carga e o modulo nunca le a chave nem chama o provedor; falta a tela editar os tetos no painel e a ponte chamar o `registrar()` antes de cada pedido.
57. A trava anti-repeticao (`vd_assistente_repeticao.py`) ja guarda a politica local anti-repeticao do assistente no diretorio de dados do usuario, fora do repo: cada pedido da sessao ganha uma impressao do texto normalizado (sem caixa, sem acento, sem pontuacao), ao chegar no teto de repeticoes iguais (padrao 3, faixa 2 a 10) o pedido trava naquela sessao, e um ciclo de dois pedidos alternados seis vezes tambem trava; `avaliar()`/`pode_pedir()` so consultam, `registrar()` conta e trava, `liberar()` so do prestador destrava e zera aquele pedido, `encerrar_sessao()` apaga a sessao; texto com cara de segredo e recusado, arquivo com campo de segredo e ignorado na carga e o modulo nunca le a chave nem chama o provedor; falta a ponte registrar cada pedido antes de executar e a tela mostrar o pedido travado no painel.

| `vd_assistente_tokens.py` | Tokens do assistente: teto local estimado por pedido e por sessao com alerta antes do teto; decisao so consulta e registro so conta se couber; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |
| `vd_assistente_repeticao.py` | Repeticao do assistente: impressao normalizada do pedido, teto de repeticoes iguais e ciclo de dois pedidos travam na sessao; liberar so do prestador; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

58. O disjuntor (`vd_assistente_disjuntor.py`) ja guarda o disjuntor local do provedor no diretorio de dados do usuario, fora do repo: fechado deixa passar, depois de falhas seguidas no limiar (padrao 3, faixa 2 a 10) abre e recusa pedido na hora sem chamar o provedor, espera o resfriamento (padrao 300 s, faixa 30 a 1800) e vira meio-aberto liberando uma unica sondagem por vez (segunda sondagem recusada), sondagem boa fecha e zera as falhas, sondagem ruim reabre e recomeca a espera, sucesso ou falha fora da sondagem no meio-aberto recusados, `avaliar()`/`pode_pedir()` so consultam, `rearmar()` manual so do prestador e texto com cara de segredo recusado; diferente das novas tentativas, que decidem se um pedido repete, o disjuntor decide se o provedor inteiro pode receber pedido agora; o modulo nunca le a chave nem chama o provedor; a ponte ja consulta o disjuntor antes de cada pedido (aberto recusa sem tocar no controlador; meio-aberto marca a sondagem) e o resultado real do provedor volta por `registrar_resultado_provedor()` da ponte, que delega a `registrar_sucesso()`/`registrar_falha()`; o estado da ponte ja traz a `situacao`; falta so a tela mostrar a situacao no painel.

| `vd_assistente_disjuntor.py` | Disjuntor do provedor do assistente: fechado/aberto/meio-aberto com limiar de falhas seguidas, espera de resfriamento e uma sondagem por vez; decisao so consulta e rearmar so do prestador; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave nem chama o provedor. |
| `vd_assistente_latencia.py` | Latencia do provedor do assistente: amostras locais de duracao por modelo (teto de 200), media/p50/p95/maximo, teto do p95 (padrao 8000 ms) com minimo de amostras pra julgar, situacao sem amostras/insuficiente/dentro/lento e aviso contado na virada pra lento; so avisa, nunca bloqueia; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave nem chama o provedor. |

59. A latencia (`vd_assistente_latencia.py`) ja guarda as amostras locais de duracao das respostas do provedor por modelo no diretorio de dados do usuario, fora do repo, calcula media/p50/p95/maximo e avisa quando o p95 passa do teto configurado (padrao 8000 ms, faixa 1000 a 120000, minimo de amostras padrao 5), sem bloquear pedido, sem ler a chave e sem chamar o provedor; falta a tela mostrar o `estado()`/`texto_simples()` no painel, o motor registrar cada resposta com `registrar()` e a reserva poder sugerir troca quando a situacao ficar lenta.

60. Os erros (`vd_assistente_erros.py`) ja guardam os erros do provedor do assistente por categoria no diretorio de dados do usuario, fora do repo: 8 categorias conhecidas (sem_rede, tempo_esgotado, limite, credencial, modelo_nao_encontrado, servidor, pedido_invalido, desconhecido; categoria fora da lista recusada, falha fechada), `classificar_status()` traduz o status HTTP pra categoria nas mesmas regras do teste de conexao, contagem por categoria e por modelo com teto de 200 guardados, ultima ocorrencia e o tipo mais frequente em linguagem simples; texto com cara de segredo e recusado, arquivo com campo de segredo e ignorado na carga e o modulo nunca le a chave nem chama o provedor; diferente da latencia (duracao), do disjuntor (estado abre/fecha) e das tentativas (se repete), este modulo so conta e ranqueia o que falhou; falta a tela mostrar o `estado()`/`texto_simples()` no painel e o motor registrar cada falha real com `registrar_status()`.
| `vd_assistente_erros.py` | Erros do provedor do assistente: registro local por categoria (8 tipos, status HTTP traduzido), contagem por categoria/modelo, ultima ocorrencia e mais frequente; so conta e resume, nunca bloqueia; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave nem chama o provedor. |

61. O ritmo (`vd_assistente_ritmo.py`) ja guarda o ritmo preventivo de pedidos do assistente no diretorio de dados do usuario, fora do repo: janela deslizante (padrao 60 s, faixa 10 a 300) com teto de pedidos por janela (padrao 20, faixa 0 a 600, 0 = sem limite), `avaliar()`/`pode_pedir()` so consultam, `registrar()` so conta se couber e devolve a espera sugerida quando a janela esta cheia, recusado conta a parte; diferente dos limites por dia/sessao (quantidade) e dos tokens (tamanho), este modulo cuida da velocidade pra nao tomar 429 do provedor; texto com cara de segredo e recusado, arquivo com campo de segredo e ignorado na carga e o modulo nunca le a chave nem chama o provedor; falta a ponte registrar cada pedido antes de enviar e a tela mostrar a situacao no painel.
| `vd_assistente_ritmo.py` | Ritmo do assistente: janela deslizante de pedidos por janela com teto configuravel e espera sugerida; decisao so consulta e registro so conta se couber; estado no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. |

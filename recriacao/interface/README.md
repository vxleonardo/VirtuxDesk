# Interface recriada — fundação visual vd

Pacote Dart próprio com a base do sistema visual vd do Virtux Desk,
escrito do zero a partir da especificação
`branding/ESPEC-RECRIACAO-05-interface.md` (passo 1 da ordem de
recriação da interface). Nada aqui é cópia do código do fork: os
arquivos nascem dos tokens, das formas e dos comportamentos
descritos na especificação.

## O que já existe

| Arquivo | Conteúdo |
| --- | --- |
| `lib/vd_tokens.dart` | `VdCores` (petróleo #012933, petróleo profundo #01222A, petróleo claro #0A3D4D, verde #ABDF2E, fundo #F5F4F0, texto #10242B, secundário #64748B, borda #D6DBDD, superfície escura #082F38, texto no escuro #F8FAFC, erro #DC4545, aviso #D99B24, fundo do banner #F3EDE2, accent #016A7E, verde do selo #5E940F), `VdRaios` (16 cards, 10 campos e botões, 18 diálogos), `VdEspacamentos`, `VdDuracoes` (hover 120 ms, menus 140/100 ms, switch 150 ms, aba 180 ms, modal 160 ms, tooltip 350 ms, pressionar 0,98), `VdTipografia` (Manrope, TextTheme claro e escuro, algarismos tabulares pros IDs) e `VdTema.light()` / `VdTema.dark()` completos |
| `lib/vd_sidebar.dart` | `VdSidebar`: barra petróleo fixa (232 px), logo no topo, itens Início, Dispositivos, Favoritos e Configurações (ativo com fundo petróleo claro e bolinha verde), rodapé com o status do serviço (`VdStatusServico`: parado, conectando, pronto) |
| `lib/vd_componentes.dart` | `VdCard` (branco arredondado com borda e sombra suave no claro, superfície escura no escuro), `VdSwitch` (trilha verde, com ou sem texto), `VdRadio` (anel com ponto verde, genérico), `VdBreadcrumb` (chevron entre itens, último é a página atual), `VdBotaoPrimario` (verde com texto petróleo) e `VdBotaoSecundario` (contorno), os dois com a microinteração de pressionar |
| `lib/vd_dialogos.dart` | Passo 4: `VdDialogoAutenticacao` (senha e variantes, login do sistema, usuário e senha, 2FA com Confiar neste dispositivo e Lembrar senha), `VdDialogoSenhaIncorreta`, `VdDialogoLoginConta` (OIDC, erro de campo/servidor e aviso de servidor sem contas), `VdDialogoCodigoVerificacao`, `VdDialogoSair` e `VdDialogoCasca`; regras puras `vdCodigoDoisFatoresValido`, `vdPodeConectar` e `vdErroCampoLogin` |
| `lib/vd_home.dart` | Passo 3: `VdNovaConexaoCard` (petróleo, ID com sugestões, Conectar só com ID válido e menu de tipos), `VdSeuDispositivoCard` (ID com copiar, senha temporária com olho/atualizar/atalho pra Segurança, aviso de serviço parado), `VdSecaoRecentes` (busca, lista/tabela, estado vazio), `VdBannerInstalacao`, `VdCartaoAjuda` e `VdHome` (ordem da ESPEC-05 §3.1 e modo somente entrada só com o cartão do dispositivo); regras puras `vdIdRemotoValido`, `vdFormatarIdExibicao` e `vdFiltrarRecentes` |
| `lib/vd_moldura.dart` | Passo 2: `VdAppFrame` (sidebar compartilhada + cabeçalho com breadcrumb, título e status; modo somente entrada sem sidebar e centrado), `VdCabecalhoConteudo`, `VdBarraAbasJanela` com `VdAbaJanela` e a regra pura `vdIndiceAposFecharAba`, e `VdAbasPar` com `VdAbaPar` (Recentes, Favoritos, Descobertos, Catálogo de endereços, Grupos), contagens tabulares e `vdAbaParParaSecaoSidebar` |
| `lib/vd_configuracoes.dart` | Passo 5: `VdPaginaConfiguracoes` e `VdAbasConfiguracao` (7 abas na ordem da ESPEC-05, sublinhado lima, Impressora só no Windows), `VdCartaoConfiguracao` com trava de cadeado, `VdGradePermissoes` (13 permissões, perfis forçados fora do personalizado), `VdCartaoTema`, `VdSliderPorcentagem`, `VdConteudoConta` (estado real sem backend de contas) e `VdConteudoSobre` (impressão digital mascarada e atribuição Baseado no RustDesk); regras puras `vdAbasVisiveis`, `vdAbaBloqueada`, `vdPermissoesEfetivas`, `vdCodecsDisponiveis`, `vdResolverEstadoImpressora` e `vdMascararImpressaoDigital` |
| `lib/vd_cm.dart` | Passo 7: `VdPainelClienteCm` e `VdJanelaCm` (CM em solicitação, conectado e chamada de voz, grade de permissões editável e estado vazio com ID próprio e estado do serviço); regras puras `vdRotuloAceite`, `vdFormatarDuracaoCm`, `vdPodeEditarPermissoesCm`, `vdAcoesCm`, `vdAoAceitarChamada` e `vdInicialCliente` |
| `lib/vd_chat.dart` | Passo 8: `VdPainelChat` e `VdBolhaChat` (chat por sessão, lados e cores diferentes, envio por Enter ou botão só com texto), `VdBotaoChat` com contador de não lidas, `VdBotaoGravar` (REC com indicador visível e permissão) e `VdOpcoesGravacao` (automáticas de saída/entrada e local pelo núcleo); regras puras `vdReceberMensagem`, `vdPodeEnviarChat`, `vdPodeGravar`, `vdDeveGravarAutomatico` e `vdEstadoGravacaoInicial` |
| `lib/vd_mobile.dart` | Passo 11: `VdHomeMobile` (abas Conexão/Compartilhar com rótulo por aba e aviso de nova versão), `VdConexaoMobile` (ID remoto e escanear QR), `VdDialogoAlertaGolpe` (Concordo preso à contagem, Não mostrar de novo), `VdCompartilharMobile` (serviço parado, cartão do dispositivo, permissões do Android, Parar serviço), `VdBarraSessaoMobile`, `VdMouseFlutuante`, `VdAjudaGestos`, `VdConfiguracoesMobile` (8 seções) e `VdArquivosMobile` (um painel por vez); regras puras `vdRotuloAbaMobile`, `vdIdDoQr`, `vdPodeConcordarAlerta`, `vdDeveMostrarAlertaGolpe`, `vdPodeCompartilharTela`, `vdMostraCredenciaisMobile` e `vdAlternarPainelArquivos` |
| `lib/vd_auditoria.dart` | Passo 12: `VdPaginaAuditoria`, `VdLinhaAuditoria`, `VdSeloEstado` e `VdEstadoDeTela` (estados vazio, erro com Tentar novamente e espera de cada tela); regras puras `vdSuperficiesObrigatorias`, `vdEstadosObrigatorios`, `vdPendenciasAuditoria`, `vdProntaParaEntrega`, `vdResumoAuditoria` e `vdPorcentagemConforme` |
| `lib/vd_interface.dart` | Arquivo único de exportação do pacote |
| `pubspec.yaml` | Pacote `vd_interface`, sem dependências além do Flutter |

## Uso

```dart
import 'package:vd_interface/vd_interface.dart';

MaterialApp(
  theme: VdTema.light(),
  darkTheme: VdTema.dark(),
  home: Row(
    children: [
      VdSidebar(
        selectedIndex: 0,
        onSelect: (i) {},
        status: VdStatusServico.pronto,
        logo: meuLogo,
      ),
      // conteúdo claro à direita
    ],
  ),
);
```

A família Manrope (arquivo variável, pesos 200 a 800) é registrada
pelo app hospedeiro, que já embute o asset da fonte; o pacote só
referencia o nome da família nos estilos.

## Próximos passos (ordem da ESPEC-05)

Passo 1, o que falta da fundação:

- campos de texto e de senha com olho, seletor (combo) e slider vd
- diálogo modal vd com as durações do sistema
- sistema de menu único (suspenso e contextual com submenus) e tooltip vd
- barra de título de janela e abas de janela

Passo 2, moldura do app: FEITO em `lib/vd_moldura.dart` (sidebar
compartilhada, breadcrumb no cabeçalho, barra de abas de janela e
página de abas de peers). Falta ligar a moldura às telas reais,
decisão do Leozera como toda troca de módulo recriado.

Passo 3, home desktop: FEITO em `lib/vd_home.dart`.

Passo 4, diálogos de conexão: FEITO em `lib/vd_dialogos.dart`.

Passo 5, configurações: FEITO em `lib/vd_configuracoes.dart`.

Passo 6, janela de sessão e barra flutuante: FEITO em `lib/vd_sessao.dart`
(`VdJanelaSessao`, `VdBarraAbasSessao`, `VdSeloConexao` que só aparece com
o dado real, `VdBarraSessao` com os 10 botões na ordem, estado salvo por
sessão, menu de ações com os 16 itens e suas condições, menu de exibição
e painel do assistente na sessão). Depois, na ordem: CM nos
três estados (7), chat e gravação (8), janelas secundárias (9),
instalador (10), mobile (11) e tema escuro completo com auditoria
final tela a tela (12).

Passo 11, mobile: FEITO em `lib/vd_mobile.dart`
(`VdHomeMobile`, `VdConexaoMobile` com leitura de QR, `VdDialogoAlertaGolpe`,
`VdCompartilharMobile`, `VdBarraSessaoMobile`, `VdMouseFlutuante`,
`VdAjudaGestos`, `VdConfiguracoesMobile` e `VdArquivosMobile`). Depois, na
ordem: tema escuro completo com auditoria final tela a tela (12).

Passo 7, CM nos três estados: FEITO em `lib/vd_cm.dart`
(`VdPainelClienteCm` com cabeçalho, cópia do ID e grade de permissões
editável, aceite com elevação quando possível, conectado com duração,
chat, elevar e desconectar, e chamada de voz no mesmo painel com
aceite separado do acesso; `VdJanelaCm` com estado vazio mostrando o
próprio ID e o estado do serviço). Depois, na ordem: janelas secundárias
(9), instalador (10), mobile (11) e tema escuro completo com
auditoria final tela a tela (12).

Passo 8, chat e gravação: FEITO em `lib/vd_chat.dart`
(`VdPainelChat` por sessão com não lidas que zeram ao abrir,
`VdBotaoGravar` REC com indicador e `VdOpcoesGravacao`). Depois,
na ordem: janelas secundárias (9), instalador (10), mobile (11) e
tema escuro completo com auditoria final tela a tela (12).

Passo 9, janelas secundárias: FEITO em `lib/vd_secundarias.dart`
(`VdJanelaArquivos` com dois painéis e fila com progresso, erro e
cancelar, `VdJanelaCamera` com girar e qualidade, `VdJanelaTerminal`
com várias abas por sessão, `VdJanelaTunel` com formulário validado
e lista de ativos, `VdPaginaAtalhos` de consulta). Depois, na ordem:
instalador (10), mobile (11) e tema escuro completo com auditoria
final tela a tela (12).

Passo 10, instalador do Windows: FEITO em `lib/vd_instalador.dart`
(`VdJanelaInstalador` com caminho e Alterar caminho, três opções
marcáveis, acordo com link pra licença, Cancelar, Aceitar e Instalar
em lima e Executar sem instalar; estados instalando com progresso e
concluído, e modo portátil com as funções reduzidas listadas; nome
interno VirtuxDesk sem espaço). Depois, na ordem: mobile (11) e tema
escuro completo com auditoria final tela a tela (12).

Passo 12, tema escuro completo e auditoria final: FEITO em `lib/vd_auditoria.dart`
(`VdPaginaAuditoria` com resumo e pendências em linguagem simples, uma linha por
superfície obrigatória com os selos dos quatro estados e o tema escuro conferido,
e `VdEstadoDeTela` com as caras de vazio, erro e espera que a auditoria confere em
cada tela). Com o passo 12, a frente de interface da recriação está fechada: os 12
passos da ESPEC-05 estão recriados. Falta só ligar os módulos recriados ao produto,
decisão do Leozera como toda troca de módulo recriado.

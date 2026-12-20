import 'package:flutter/material.dart';

import 'vd_componentes.dart';
import 'vd_tokens.dart';

/// Mobile recriado (ESPEC-RECRIACAO-05 §4 e passo 11 da ordem):
/// home com abas inferiores, conexão com leitura de QR, compartilhar
/// tela com alerta de golpe, sessão remota com gestos e mouse
/// flutuante, configurações em lista e as janelas móveis de arquivos,
/// câmera e terminal. Código novo, escrito da especificação; os
/// tokens vd valem aqui também, como a especificação pede.

// ---------------------------------------------------------------------------
// Regras puras
// ---------------------------------------------------------------------------

/// Abas inferiores da home mobile (§4.1).
enum VdAbaMobile { conexao, compartilhar }

/// Rótulo da página conforme a aba (§4.1): a mesma aba muda o título.
String vdRotuloAbaMobile(VdAbaMobile aba) {
  switch (aba) {
    case VdAbaMobile.conexao:
      return 'Conexão de saída';
    case VdAbaMobile.compartilhar:
      return 'Conexão de entrada';
  }
}

/// Estado do serviço no aparelho que será acessado (§4.3).
enum VdEstadoServicoMobile { parado, naoPronto, conectando, pronto }

/// O cartão Seu dispositivo só mostra ID e senha com o serviço pronto
/// ou conectando; parado, mostra o convite pra iniciar (§4.3, §6.7).
bool vdMostraCredenciaisMobile(VdEstadoServicoMobile estado) =>
    estado == VdEstadoServicoMobile.conectando ||
    estado == VdEstadoServicoMobile.pronto;

/// Extrai o ID de um QR lido (§4.2): o QR traz o ID, com ou sem os
/// espaços de agrupamento da exibição; qualquer outra coisa volta
/// vazia e a leitura é recusada sem conectar em nada.
String vdIdDoQr(String lido) {
  final digitos = lido.trim().replaceAll(RegExp(r'[^0-9]'), '');
  if (digitos.length < 6 || digitos.length > 12) return '';
  return digitos;
}

/// Ações do menu de um aparelho na lista mobile (§4.2), na ordem da
/// especificação.
enum VdAcaoPeerMobile {
  conectar,
  arquivos,
  camera,
  terminal,
  tunel,
  renomear,
  favorito,
  apagar,
}

/// O botão Concordo do alerta de golpe (§4.3) só libera quando a
/// contagem regressiva termina; Recusar está sempre disponível.
bool vdPodeConcordarAlerta(int segundosRestantes) => segundosRestantes <= 0;

/// O alerta de golpe aparece antes de compartilhar, salvo quando a
/// pessoa marcou "Não mostrar de novo" numa vez anterior (§4.3, §6.7).
bool vdDeveMostrarAlertaGolpe({required bool dispensadoAntes}) =>
    !dispensadoAntes;

/// Permissões do Android no compartilhar (§4.3): cada uma tem estado
/// próprio e o caminho pra conceder é do sistema, nunca do app.
enum VdPermissaoAndroid {
  capturaTela,
  controleEntrada,
  transferenciaArquivos,
  acessibilidade,
  sobreposicao,
  bateria,
}

String vdRotuloPermissaoAndroid(VdPermissaoAndroid permissao) {
  switch (permissao) {
    case VdPermissaoAndroid.capturaTela:
      return 'Captura de tela';
    case VdPermissaoAndroid.controleEntrada:
      return 'Controle de entrada';
    case VdPermissaoAndroid.transferenciaArquivos:
      return 'Transferência de arquivos';
    case VdPermissaoAndroid.acessibilidade:
      return 'Acessibilidade';
    case VdPermissaoAndroid.sobreposicao:
      return 'Janela flutuante';
    case VdPermissaoAndroid.bateria:
      return 'Ignorar otimizações de bateria';
  }
}

/// Sem captura de tela concedida não há o que compartilhar (§4.3):
/// as demais permissões ligam recursos, esta é a porta de entrada.
bool vdPodeCompartilharTela(Set<VdPermissaoAndroid> concedidas) =>
    concedidas.contains(VdPermissaoAndroid.capturaTela);

/// Gestos da sessão remota mobile (§4.4).
enum VdGestoSessaoMobile { mover, tocar, cliqueDireito, rolar, zoom }

/// Mouse flutuante é opcional (§4.4): desligado, os gestos mandam;
/// ligado, os botões de clique aparecem sobre o canvas.
bool vdMostraMouseFlutuante({required bool mouseFlutuanteLigado}) =>
    mouseFlutuanteLigado;

/// Teclas extras do teclado virtual são configuráveis (§4.4/§4.6):
/// a faixa só aparece quando a pessoa ligou a opção.
bool vdMostraTeclasExtras({required bool teclasExtrasLigadas}) =>
    teclasExtrasLigadas;

/// Painel visível nos arquivos mobile (§4.6): um por vez, com
/// alternância entre o aparelho local e o remoto.
enum VdPainelArquivosMobile { local, remoto }

VdPainelArquivosMobile vdAlternarPainelArquivos(
        VdPainelArquivosMobile atual) =>
    atual == VdPainelArquivosMobile.local
        ? VdPainelArquivosMobile.remoto
        : VdPainelArquivosMobile.local;

/// Seções das configurações mobile (§4.5), na ordem da especificação.
enum VdSecaoConfigMobile {
  conta,
  configuracoes,
  servidor,
  codecHardware,
  seguranca,
  exibicao,
  atalhos,
  sobre,
}

String vdRotuloSecaoConfigMobile(VdSecaoConfigMobile secao) {
  switch (secao) {
    case VdSecaoConfigMobile.conta:
      return 'Conta';
    case VdSecaoConfigMobile.configuracoes:
      return 'Configurações';
    case VdSecaoConfigMobile.servidor:
      return 'Servidor';
    case VdSecaoConfigMobile.codecHardware:
      return 'Codec de hardware';
    case VdSecaoConfigMobile.seguranca:
      return 'Segurança';
    case VdSecaoConfigMobile.exibicao:
      return 'Exibição';
    case VdSecaoConfigMobile.atalhos:
      return 'Atalhos de teclado';
    case VdSecaoConfigMobile.sobre:
      return 'Sobre';
  }
}

// ---------------------------------------------------------------------------
// Widgets
// ---------------------------------------------------------------------------

/// Casca da home mobile: título do app, aviso de nova versão quando
/// existe e abas inferiores Conexão / Compartilhar tela (§4.1).
class VdHomeMobile extends StatelessWidget {
  const VdHomeMobile({
    super.key,
    required this.aba,
    required this.onAba,
    required this.conteudo,
    this.temNovaVersao = false,
  });

  final VdAbaMobile aba;
  final ValueChanged<VdAbaMobile> onAba;
  final Widget conteudo;
  final bool temNovaVersao;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    return Scaffold(
      backgroundColor: dark ? VdCores.petroleoProfundo : VdCores.fundoConteudo,
      appBar: AppBar(
        title: Text(vdRotuloAbaMobile(aba)),
        backgroundColor: dark ? VdCores.superficieEscura : VdCores.superficie,
        foregroundColor: dark ? VdCores.textoSobreEscuro : VdCores.textoEscuro,
        elevation: 0,
      ),
      body: Column(
        children: [
          if (temNovaVersao)
            Container(
              width: double.infinity,
              color: VdCores.fundoBanner,
              padding: const EdgeInsets.all(VdEspacamentos.m),
              child: const Text('Há uma nova versão disponível.'),
            ),
          Expanded(child: conteudo),
        ],
      ),
      bottomNavigationBar: BottomNavigationBar(
        currentIndex: aba.index,
        onTap: (i) => onAba(VdAbaMobile.values[i]),
        selectedItemColor: VdCores.petroleo,
        items: const [
          BottomNavigationBarItem(
            icon: Icon(Icons.open_in_new),
            label: 'Conexão',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.screen_share_outlined),
            label: 'Compartilhar tela',
          ),
        ],
      ),
    );
  }
}

/// Conexão mobile (§4.2): campo ID remoto, Conectar e o botão de
/// escanear QR, que devolve o ID lido pro mesmo campo.
class VdConexaoMobile extends StatelessWidget {
  const VdConexaoMobile({
    super.key,
    required this.controller,
    required this.podeConectar,
    required this.onConectar,
    required this.onEscanearQr,
  });

  final TextEditingController controller;
  final bool podeConectar;
  final VoidCallback onConectar;
  final VoidCallback onEscanearQr;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(VdEspacamentos.g),
      child: VdCard(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextField(
              controller: controller,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(
                labelText: 'ID remoto',
                border: OutlineInputBorder(
                  borderRadius: VdRaios.campoBordas,
                ),
              ),
            ),
            const SizedBox(height: VdEspacamentos.m),
            Row(
              children: [
                Expanded(
                  child: VdBotaoPrimario(
                    label: 'Conectar',
                    onPressed: podeConectar ? onConectar : null,
                  ),
                ),
                const SizedBox(width: VdEspacamentos.p),
                IconButton(
                  icon: const Icon(Icons.qr_code_scanner),
                  tooltip: 'Escanear QR code',
                  onPressed: onEscanearQr,
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// Alerta de golpe (§4.3): aparece antes de compartilhar, com a caixa
/// "Não mostrar de novo" e o Concordo preso à contagem regressiva.
class VdDialogoAlertaGolpe extends StatelessWidget {
  const VdDialogoAlertaGolpe({
    super.key,
    required this.segundosRestantes,
    required this.naoMostrarDeNovo,
    required this.onNaoMostrarDeNovo,
    required this.onConcordar,
    required this.onRecusar,
  });

  final int segundosRestantes;
  final bool naoMostrarDeNovo;
  final ValueChanged<bool> onNaoMostrarDeNovo;
  final VoidCallback onConcordar;
  final VoidCallback onRecusar;

  @override
  Widget build(BuildContext context) {
    final pode = vdPodeConcordarAlerta(segundosRestantes);
    return AlertDialog(
      shape: const RoundedRectangleBorder(borderRadius: VdRaios.dialogoBordas),
      title: const Text('Cuidado com golpes'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Só compartilhe sua tela com quem você conhece e em quem '
            'confia. Nunca informe senhas de banco nem códigos '
            'recebidos por mensagem durante um atendimento.',
          ),
          const SizedBox(height: VdEspacamentos.m),
          Row(
            children: [
              Checkbox(
                value: naoMostrarDeNovo,
                onChanged: (v) => onNaoMostrarDeNovo(v ?? false),
              ),
              const Expanded(child: Text('Não mostrar de novo')),
            ],
          ),
        ],
      ),
      actions: [
        TextButton(onPressed: onRecusar, child: const Text('Recusar')),
        VdBotaoPrimario(
          label: pode ? 'Concordo' : 'Concordo ($segundosRestantes)',
          onPressed: pode ? onConcordar : null,
        ),
      ],
    );
  }
}

/// Compartilhar tela (§4.3): serviço parado com Iniciar serviço, ou o
/// cartão do dispositivo com status, ID e senha de uso único, a lista
/// de permissões do Android e o Parar serviço.
class VdCompartilharMobile extends StatelessWidget {
  const VdCompartilharMobile({
    super.key,
    required this.estado,
    required this.meuId,
    required this.senhaUsoUnico,
    required this.permissoesConcedidas,
    required this.onIniciarServico,
    required this.onPararServico,
    required this.onCopiar,
    required this.onAtualizarSenha,
    required this.onConcederPermissao,
  });

  final VdEstadoServicoMobile estado;
  final String meuId;
  final String senhaUsoUnico;
  final Set<VdPermissaoAndroid> permissoesConcedidas;
  final VoidCallback onIniciarServico;
  final VoidCallback onPararServico;
  final ValueChanged<String> onCopiar;
  final VoidCallback onAtualizarSenha;
  final ValueChanged<VdPermissaoAndroid> onConcederPermissao;

  @override
  Widget build(BuildContext context) {
    if (estado == VdEstadoServicoMobile.parado) {
      return Padding(
        padding: const EdgeInsets.all(VdEspacamentos.g),
        child: VdCard(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text(
                'Serviço não está em execução',
                style: TextStyle(fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: VdEspacamentos.p),
              const Text(
                'Inicie o serviço pra que um prestador de confiança '
                'possa acessar este aparelho.',
              ),
              const SizedBox(height: VdEspacamentos.m),
              VdBotaoPrimario(
                label: 'Iniciar serviço',
                onPressed: onIniciarServico,
              ),
            ],
          ),
        ),
      );
    }
    return ListView(
      padding: const EdgeInsets.all(VdEspacamentos.g),
      children: [
        VdCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Seu dispositivo',
                style: TextStyle(fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: VdEspacamentos.p),
              Row(
                children: [
                  Expanded(child: Text(meuId)),
                  IconButton(
                    icon: const Icon(Icons.copy_outlined),
                    tooltip: 'Copiar',
                    onPressed: () => onCopiar(meuId),
                  ),
                ],
              ),
              if (vdMostraCredenciaisMobile(estado))
                Row(
                  children: [
                    Expanded(child: Text(senhaUsoUnico)),
                    IconButton(
                      icon: const Icon(Icons.copy_outlined),
                      tooltip: 'Copiar',
                      onPressed: () => onCopiar(senhaUsoUnico),
                    ),
                    IconButton(
                      icon: const Icon(Icons.refresh),
                      tooltip: 'Atualizar senha',
                      onPressed: onAtualizarSenha,
                    ),
                  ],
                ),
            ],
          ),
        ),
        const SizedBox(height: VdEspacamentos.g),
        for (final permissao in VdPermissaoAndroid.values)
          ListTile(
            title: Text(vdRotuloPermissaoAndroid(permissao)),
            trailing: permissoesConcedidas.contains(permissao)
                ? const Icon(Icons.check_circle, color: VdCores.corId)
                : TextButton(
                    onPressed: () => onConcederPermissao(permissao),
                    child: const Text('Conceder'),
                  ),
          ),
        const SizedBox(height: VdEspacamentos.g),
        VdBotaoSecundario(label: 'Parar serviço', onPressed: onPararServico),
      ],
    );
  }
}

/// Barra de ferramentas da sessão remota mobile (§4.4): teclado,
/// chat, ações, exibição, gravar, configurações rápidas e desconectar.
class VdBarraSessaoMobile extends StatelessWidget {
  const VdBarraSessaoMobile({
    super.key,
    required this.onTeclado,
    required this.onChat,
    required this.onAcoes,
    required this.onExibicao,
    required this.onGravar,
    required this.gravando,
    required this.onConfigRapidas,
    required this.onDesconectar,
    required this.onAjudaGestos,
  });

  final VoidCallback onTeclado;
  final VoidCallback onChat;
  final VoidCallback onAcoes;
  final VoidCallback onExibicao;
  final VoidCallback onGravar;
  final bool gravando;
  final VoidCallback onConfigRapidas;
  final VoidCallback onDesconectar;
  final VoidCallback onAjudaGestos;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: VdCores.petroleoProfundo,
      child: SafeArea(
        top: false,
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceAround,
          children: [
            IconButton(
              icon: const Icon(Icons.keyboard_outlined),
              color: VdCores.textoSobreEscuro,
              tooltip: 'Teclado',
              onPressed: onTeclado,
            ),
            IconButton(
              icon: const Icon(Icons.chat_bubble_outline),
              color: VdCores.textoSobreEscuro,
              tooltip: 'Chat',
              onPressed: onChat,
            ),
            IconButton(
              icon: const Icon(Icons.more_horiz),
              color: VdCores.textoSobreEscuro,
              tooltip: 'Ações',
              onPressed: onAcoes,
            ),
            IconButton(
              icon: const Icon(Icons.monitor_outlined),
              color: VdCores.textoSobreEscuro,
              tooltip: 'Exibição',
              onPressed: onExibicao,
            ),
            IconButton(
              icon: Icon(
                gravando ? Icons.stop_circle : Icons.fiber_manual_record,
              ),
              color: gravando ? VdCores.erro : VdCores.textoSobreEscuro,
              tooltip: 'Gravar',
              onPressed: onGravar,
            ),
            IconButton(
              icon: const Icon(Icons.tune),
              color: VdCores.textoSobreEscuro,
              tooltip: 'Configurações da sessão',
              onPressed: onConfigRapidas,
            ),
            IconButton(
              icon: const Icon(Icons.gesture),
              color: VdCores.textoSobreEscuro,
              tooltip: 'Ajuda de gestos',
              onPressed: onAjudaGestos,
            ),
            IconButton(
              icon: const Icon(Icons.call_end),
              color: VdCores.erro,
              tooltip: 'Desconectar',
              onPressed: onDesconectar,
            ),
          ],
        ),
      ),
    );
  }
}

/// Mouse flutuante (§4.4): botões de clique sobre o canvas, só quando
/// a opção está ligada.
class VdMouseFlutuante extends StatelessWidget {
  const VdMouseFlutuante({
    super.key,
    required this.onCliqueEsquerdo,
    required this.onCliqueDireito,
  });

  final VoidCallback onCliqueEsquerdo;
  final VoidCallback onCliqueDireito;

  @override
  Widget build(BuildContext context) {
    return Card(
      color: VdCores.petroleoClaro,
      shape: const RoundedRectangleBorder(borderRadius: VdRaios.cartaoBordas),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          IconButton(
            icon: const Icon(Icons.mouse_outlined),
            color: VdCores.textoSobreEscuro,
            tooltip: 'Clique',
            onPressed: onCliqueEsquerdo,
          ),
          IconButton(
            icon: const Icon(Icons.ads_click),
            color: VdCores.textoSobreEscuro,
            tooltip: 'Clique direito',
            onPressed: onCliqueDireito,
          ),
        ],
      ),
    );
  }
}

/// Ajuda de gestos (§4.4): orientação curta dos gestos da sessão,
/// acessível a partir da própria sessão.
class VdAjudaGestos extends StatelessWidget {
  const VdAjudaGestos({super.key});

  static const List<(IconData, String)> _gestos = [
    (Icons.touch_app_outlined, 'Toque: clique no ponto tocado'),
    (Icons.open_with, 'Arrastar com um dedo: move o mouse'),
    (Icons.swap_vert, 'Arrastar com dois dedos: rola a tela'),
    (Icons.zoom_in, 'Pinça: dá zoom na área remota'),
    (Icons.back_hand_outlined, 'Toque longo: clique direito'),
  ];

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(VdEspacamentos.g),
      children: [
        const Text(
          'Gestos da sessão',
          style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
        ),
        const SizedBox(height: VdEspacamentos.m),
        for (final (icone, texto) in _gestos)
          ListTile(leading: Icon(icone), title: Text(texto)),
      ],
    );
  }
}

/// Configurações mobile (§4.5): lista de seções no padrão do sistema.
class VdConfiguracoesMobile extends StatelessWidget {
  const VdConfiguracoesMobile({super.key, required this.onSecao});

  final ValueChanged<VdSecaoConfigMobile> onSecao;

  @override
  Widget build(BuildContext context) {
    return ListView(
      children: [
        for (final secao in VdSecaoConfigMobile.values)
          ListTile(
            title: Text(vdRotuloSecaoConfigMobile(secao)),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => onSecao(secao),
          ),
      ],
    );
  }
}

/// Arquivos mobile (§4.6): um painel por vez, com o botão que alterna
/// entre o aparelho local e o remoto sobre a mesma fila.
class VdArquivosMobile extends StatelessWidget {
  const VdArquivosMobile({
    super.key,
    required this.painel,
    required this.onAlternar,
    required this.conteudo,
  });

  final VdPainelArquivosMobile painel;
  final VoidCallback onAlternar;
  final Widget conteudo;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.all(VdEspacamentos.m),
          child: Row(
            children: [
              Expanded(
                child: Text(
                  painel == VdPainelArquivosMobile.local
                      ? 'Este aparelho'
                      : 'Aparelho remoto',
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
              ),
              VdBotaoSecundario(
                label: painel == VdPainelArquivosMobile.local
                    ? 'Ver remoto'
                    : 'Ver local',
                onPressed: onAlternar,
              ),
            ],
          ),
        ),
        Expanded(child: conteudo),
      ],
    );
  }
}

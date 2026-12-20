import 'package:flutter/material.dart';

import 'vd_componentes.dart';
import 'vd_tokens.dart';

/// Sessão remota e barra flutuante recriadas (ESPEC-05, passo 6,
/// §3.7 a §3.10).
///
/// Janela de sessão: barra de abas com selo de conexão que só
/// aparece com o dado real, fundo vdDarkSurface ao redor da área
/// remota e estados de aguardando imagem e de reconexão. Barra
/// flutuante escura: fixa ou solta, recolhe, encosta nas bordas,
/// some sozinha quando solta e volta ao aproximar o mouse, com o
/// estado salvo por sessão. Menus de ações e de exibição seguem a
/// ordem e as condições da especificação.
///
/// Código novo, escrito a partir da especificação. Nenhuma função,
/// opção ou chamada do produto atual é alterada por este arquivo:
/// quem chama fornece o estado real da sessão e recebe cada ação
/// por callback. O assistente mostra o estado real (configurado ou
/// não) e a chave de API nunca passa por esta interface.

/// Segurança da conexão, vinda do evento real de conexão pronta.
/// Desconhecido: o selo não aparece, nunca verde sem o dado.
enum VdSegurancaConexao { desconhecida, segura, insegura }

enum VdTipoConexao { desconhecido, direta, relay }

/// Uma aba de sessão na barra superior da janela de sessão.
class VdAbaSessao {
  final String id;
  final String nomeDispositivo;
  final VdSegurancaConexao seguranca;
  final VdTipoConexao tipo;
  final String textoConexao;
  final String impressaoDigital;
  final int naoLidasChat;
  final bool dicaMouseRelativo;

  const VdAbaSessao({
    required this.id,
    required this.nomeDispositivo,
    this.seguranca = VdSegurancaConexao.desconhecida,
    this.tipo = VdTipoConexao.desconhecido,
    this.textoConexao = '',
    this.impressaoDigital = '',
    this.naoLidasChat = 0,
    this.dicaMouseRelativo = false,
  });
}

/// Rótulo do selo de conexão, ou null quando não deve aparecer.
String? vdRotuloSelo(VdSegurancaConexao seguranca) {
  return switch (seguranca) {
    VdSegurancaConexao.segura => 'Conexão Segura',
    VdSegurancaConexao.insegura => 'Conexão Insegura',
    VdSegurancaConexao.desconhecida => null,
  };
}

/// Cor do selo: lima quando segura, vdWarn quando insegura.
Color? vdCorSelo(VdSegurancaConexao seguranca) {
  return switch (seguranca) {
    VdSegurancaConexao.segura => VdCores.lima,
    VdSegurancaConexao.insegura => VdCores.aviso,
    VdSegurancaConexao.desconhecida => null,
  };
}

/// Texto do tooltip do ícone de segurança da aba.
String vdTooltipSeguranca(VdAbaSessao aba) {
  final List<String> partes = <String>[];
  if (aba.textoConexao.isNotEmpty) partes.add(aba.textoConexao);
  if (aba.impressaoDigital.isNotEmpty) {
    partes.add('Impressão digital: ${aba.impressaoDigital}');
  }
  return partes.join('\n');
}

/// Estado visual da área remota.
enum VdEstadoAreaRemota { aguardandoImagem, ativa, reconectando }

/// Moldura da janela de sessão: abas no topo e área remota sobre
/// o fundo escuro vd nos dois temas. Tela cheia esconde a barra.
class VdJanelaSessao extends StatelessWidget {
  final List<VdAbaSessao> abas;
  final int abaAtiva;
  final ValueChanged<int>? onSelecionarAba;
  final ValueChanged<int>? onFecharAba;
  final bool telaCheia;
  final VdEstadoAreaRemota estado;
  final Widget areaRemota;
  final Widget? barraFlutuante;

  const VdJanelaSessao({
    super.key,
    required this.abas,
    required this.abaAtiva,
    this.onSelecionarAba,
    this.onFecharAba,
    this.telaCheia = false,
    this.estado = VdEstadoAreaRemota.ativa,
    required this.areaRemota,
    this.barraFlutuante,
  });

  @override
  Widget build(BuildContext context) {
    final Widget conteudo = switch (estado) {
      VdEstadoAreaRemota.aguardandoImagem => const Center(
          child: Text('Aguardando imagem...'),
        ),
      VdEstadoAreaRemota.reconectando => const Center(
          child: Text('Reconectando...'),
        ),
      VdEstadoAreaRemota.ativa => areaRemota,
    };
    return ColoredBox(
      color: VdCores.superficieEscura,
      child: Column(
        children: <Widget>[
          if (!telaCheia)
            VdBarraAbasSessao(
              abas: abas,
              abaAtiva: abaAtiva,
              onSelecionar: onSelecionarAba,
              onFechar: onFecharAba,
            ),
          Expanded(
            child: Stack(
              children: <Widget>[
                Positioned.fill(child: conteudo),
                if (barraFlutuante != null)
                  Align(
                    alignment: Alignment.topCenter,
                    child: barraFlutuante!,
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Barra de abas de sessão, uma aba por sessão aberta.
class VdBarraAbasSessao extends StatelessWidget {
  final List<VdAbaSessao> abas;
  final int abaAtiva;
  final ValueChanged<int>? onSelecionar;
  final ValueChanged<int>? onFechar;

  const VdBarraAbasSessao({
    super.key,
    required this.abas,
    required this.abaAtiva,
    this.onSelecionar,
    this.onFechar,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      color: VdCores.petroleoProfundo,
      child: Row(
        children: <Widget>[
          for (int i = 0; i < abas.length; i++)
            InkWell(
              onTap: () => onSelecionar?.call(i),
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: VdEspacamentos.m,
                  vertical: VdEspacamentos.p,
                ),
                decoration: BoxDecoration(
                  border: Border(
                    bottom: BorderSide(
                      color: i == abaAtiva
                          ? VdCores.lima
                          : Colors.transparent,
                      width: 2,
                    ),
                  ),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: <Widget>[
                    if (vdRotuloSelo(abas[i].seguranca) != null)
                      Tooltip(
                        message: vdTooltipSeguranca(abas[i]),
                        child: Icon(
                          Icons.shield,
                          size: 14,
                          color: vdCorSelo(abas[i].seguranca),
                        ),
                      ),
                    const SizedBox(width: VdEspacamentos.pp),
                    Text(
                      abas[i].nomeDispositivo,
                      style: const TextStyle(
                        fontFamily: VdTipografia.familiaFonte,
                        color: VdCores.textoSobreEscuro,
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    if (abas[i].naoLidasChat > 0) ...<Widget>[
                      const SizedBox(width: VdEspacamentos.pp),
                      CircleAvatar(
                        radius: 8,
                        backgroundColor: VdCores.erro,
                        child: Text(
                          '${abas[i].naoLidasChat}',
                          style: const TextStyle(
                            fontSize: 10,
                            color: Colors.white,
                          ),
                        ),
                      ),
                    ],
                    if (onFechar != null)
                      IconButton(
                        iconSize: 14,
                        icon: const Icon(Icons.close,
                            color: VdCores.textoSobreEscuro),
                        onPressed: () => onFechar!.call(i),
                      ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// Selo legível de conexão. Sem dado real, não renderiza nada.
class VdSeloConexao extends StatelessWidget {
  final VdSegurancaConexao seguranca;
  const VdSeloConexao({super.key, required this.seguranca});

  @override
  Widget build(BuildContext context) {
    final String? rotulo = vdRotuloSelo(seguranca);
    if (rotulo == null) return const SizedBox.shrink();
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: <Widget>[
        Icon(Icons.shield, size: 14, color: vdCorSelo(seguranca)),
        const SizedBox(width: VdEspacamentos.pp),
        Text(rotulo),
      ],
    );
  }
}

/// Posição de encosto da barra flutuante.
enum VdBordaBarra { nenhuma, topo, esquerda, direita, base }

/// Estado da barra flutuante, salvo por sessão.
class VdEstadoBarra {
  final bool fixa;
  final bool recolhida;
  final VdBordaBarra borda;
  final bool visivel;

  const VdEstadoBarra({
    this.fixa = false,
    this.recolhida = false,
    this.borda = VdBordaBarra.nenhuma,
    this.visivel = true,
  });

  VdEstadoBarra copiar({
    bool? fixa,
    bool? recolhida,
    VdBordaBarra? borda,
    bool? visivel,
  }) {
    return VdEstadoBarra(
      fixa: fixa ?? this.fixa,
      recolhida: recolhida ?? this.recolhida,
      borda: borda ?? this.borda,
      visivel: visivel ?? this.visivel,
    );
  }
}

/// A barra some sozinha só quando está solta, não recolhida e
/// o mouse saiu de perto. Fixada ou recolhida, ela fica.
bool vdBarraDeveSumir(VdEstadoBarra estado, {required bool mousePerto}) {
  return !estado.fixa && !estado.recolhida && !mousePerto;
}

/// Botões da barra, na ordem da especificação.
enum VdBotaoBarra {
  fixar,
  trocarMonitor,
  acoes,
  exibicao,
  teclado,
  chat,
  chamadaVoz,
  gravar,
  assistente,
  fechar,
}

extension VdBotaoBarraInfo on VdBotaoBarra {
  String get rotulo => switch (this) {
        VdBotaoBarra.fixar => 'Fixar',
        VdBotaoBarra.trocarMonitor => 'Trocar de monitor',
        VdBotaoBarra.acoes => 'Ações',
        VdBotaoBarra.exibicao => 'Exibição',
        VdBotaoBarra.teclado => 'Teclado',
        VdBotaoBarra.chat => 'Chat',
        VdBotaoBarra.chamadaVoz => 'Chamada de voz',
        VdBotaoBarra.gravar => 'Gravar',
        VdBotaoBarra.assistente => 'Assistente',
        VdBotaoBarra.fechar => 'Fechar',
      };

  IconData get icone => switch (this) {
        VdBotaoBarra.fixar => Icons.push_pin_outlined,
        VdBotaoBarra.trocarMonitor => Icons.monitor_outlined,
        VdBotaoBarra.acoes => Icons.bolt_outlined,
        VdBotaoBarra.exibicao => Icons.display_settings_outlined,
        VdBotaoBarra.teclado => Icons.keyboard_outlined,
        VdBotaoBarra.chat => Icons.chat_bubble_outline,
        VdBotaoBarra.chamadaVoz => Icons.call_outlined,
        VdBotaoBarra.gravar => Icons.fiber_manual_record,
        VdBotaoBarra.assistente => Icons.smart_toy_outlined,
        VdBotaoBarra.fechar => Icons.power_settings_new,
      };
}

/// Barra flutuante escura vd sobre a área remota.
class VdBarraSessao extends StatelessWidget {
  final VdEstadoBarra estado;
  final int naoLidasChat;
  final bool gravando;
  final ValueChanged<VdBotaoBarra>? onBotao;

  const VdBarraSessao({
    super.key,
    required this.estado,
    this.naoLidasChat = 0,
    this.gravando = false,
    this.onBotao,
  });

  @override
  Widget build(BuildContext context) {
    if (!estado.visivel) return const SizedBox.shrink();
    return Container(
      margin: const EdgeInsets.all(VdEspacamentos.p),
      decoration: BoxDecoration(
        color: VdCores.superficieEscura,
        borderRadius: VdRaios.cartaoBordas,
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          for (final VdBotaoBarra botao in VdBotaoBarra.values)
            if (!estado.recolhida || botao == VdBotaoBarra.fixar)
              Stack(
                children: <Widget>[
                  IconButton(
                    tooltip: botao.rotulo,
                    icon: Icon(
                      botao.icone,
                      color: botao == VdBotaoBarra.fechar
                          ? VdCores.erro
                          : botao == VdBotaoBarra.gravar && gravando
                              ? VdCores.erro
                              : VdCores.textoSobreEscuro,
                    ),
                    onPressed: () => onBotao?.call(botao),
                  ),
                  if (botao == VdBotaoBarra.chat && naoLidasChat > 0)
                    Positioned(
                      right: 2,
                      top: 2,
                      child: CircleAvatar(
                        radius: 7,
                        backgroundColor: VdCores.erro,
                        child: Text(
                          '$naoLidasChat',
                          style: const TextStyle(
                            fontSize: 9,
                            color: Colors.white,
                          ),
                        ),
                      ),
                    ),
                  if (botao == VdBotaoBarra.gravar && gravando)
                    const Positioned(
                      left: 4,
                      top: 4,
                      child: Text(
                        'REC',
                        style: TextStyle(
                          fontSize: 8,
                          color: VdCores.erro,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ),
                ],
              ),
        ],
      ),
    );
  }
}

/// Contexto que decide quais itens do menu de ações aparecem.
class VdContextoAcoes {
  final bool conexaoPadrao;
  final bool permissaoTeclado;
  final bool menuElevacaoAplicavel;
  final bool parAndroid;
  final bool parLinuxWayland;
  final bool sasHabilitado;
  final bool parLinux;
  final bool somenteVisualizacao;
  final bool parWindows;
  final bool sessaoUnicaDoPar;
  final bool versaoParSuficiente;
  final bool entradaBloqueada;

  const VdContextoAcoes({
    this.conexaoPadrao = false,
    this.permissaoTeclado = false,
    this.menuElevacaoAplicavel = false,
    this.parAndroid = false,
    this.parLinuxWayland = false,
    this.sasHabilitado = false,
    this.parLinux = false,
    this.somenteVisualizacao = false,
    this.parWindows = false,
    this.sessaoUnicaDoPar = false,
    this.versaoParSuficiente = false,
    this.entradaBloqueada = false,
  });
}

/// Item do menu de ações, na ordem real da especificação §3.9.
class VdItemAcao {
  final String id;
  final String rotulo;
  const VdItemAcao(this.id, this.rotulo);
}

/// Os 16 itens do menu de ações filtrados pelas condições reais.
/// Gravar e privacidade não moram neste menu.
List<VdItemAcao> vdItensAcoes(VdContextoAcoes c) {
  final bool elevacao = c.conexaoPadrao &&
      c.permissaoTeclado &&
      c.menuElevacaoAplicavel;
  final List<VdItemAcao> itens = <VdItemAcao>[];
  if (elevacao) {
    itens.add(const VdItemAcao('elevar', 'Pedir elevação'));
    itens.add(const VdItemAcao('senha_sistema', 'Senha do sistema'));
  }
  if (!c.parAndroid) {
    itens.add(const VdItemAcao('colar', 'Colar área de transferência'));
  }
  if (c.parLinuxWayland) {
    itens.add(const VdItemAcao('dica_wayland', 'Teclado no Wayland'));
  }
  itens.add(const VdItemAcao('arquivos', 'Transferir arquivos'));
  itens.add(const VdItemAcao('camera', 'Visualizar câmera'));
  itens.add(const VdItemAcao('terminal', 'Terminal (beta)'));
  itens.add(const VdItemAcao('tunel', 'Tunelamento TCP'));
  itens.add(const VdItemAcao('anotacoes', 'Anotações'));
  if ((c.parLinux || c.sasHabilitado) && !c.somenteVisualizacao) {
    itens.add(const VdItemAcao('ctrl_alt_del', 'Enviar Ctrl+Alt+Del'));
  }
  itens.add(const VdItemAcao('reiniciar', 'Reiniciar dispositivo remoto'));
  itens.add(const VdItemAcao('bloquear_pc', 'Bloquear computador'));
  if (c.parWindows && c.permissaoTeclado) {
    itens.add(VdItemAcao(
      'bloquear_entrada',
      c.entradaBloqueada
          ? 'Desbloquear entrada do usuário'
          : 'Bloquear entrada do usuário',
    ));
  }
  if (c.sessaoUnicaDoPar && c.versaoParSuficiente && c.permissaoTeclado) {
    itens.add(const VdItemAcao('trocar_lado', 'Trocar de lado'));
  }
  itens.add(const VdItemAcao('atualizar', 'Atualizar'));
  itens.add(const VdItemAcao('capturar', 'Capturar tela'));
  return itens;
}

/// Capturar tela tem resfriamento de 30 s: durante ele o item
/// mostra Capturando... e fica desabilitado.
bool vdCapturaDisponivel(DateTime? ultimaCaptura, DateTime agora) {
  if (ultimaCaptura == null) return true;
  return agora.difference(ultimaCaptura) >= const Duration(seconds: 30);
}

String vdRotuloCaptura(DateTime? ultimaCaptura, DateTime agora) {
  return vdCapturaDisponivel(ultimaCaptura, agora)
      ? 'Capturar tela'
      : 'Capturando...';
}

/// Estilos e escolhas do menu de exibição (§3.10).
enum VdEstiloVisualizacaoSessao { original, adaptada, personalizada }

enum VdEstiloRolagemSessao { automatica, barra, bordas }

enum VdQualidadeImagemSessao { baixa, equilibrada, alta, personalizada }

enum VdCodecVideo { automatico, vp8, vp9, av1, h264, h265 }

/// Codecs oferecidos: só os que o par e este lado suportam.
List<VdCodecVideo> vdCodecsOferecidos(Set<VdCodecVideo> suportados) {
  return VdCodecVideo.values
      .where((VdCodecVideo v) =>
          v == VdCodecVideo.automatico || suportados.contains(v))
      .toList(growable: false);
}

/// Estado do menu de exibição, sempre vindo da sessão real.
class VdEstadoExibicao {
  final VdEstiloVisualizacaoSessao estilo;
  final double escalaPersonalizada;
  final VdEstiloRolagemSessao rolagem;
  final double espessuraBorda;
  final VdQualidadeImagemSessao qualidade;
  final VdCodecVideo codec;
  final bool mostrarCursorRemoto;
  final bool seguirCursorRemoto;
  final bool seguirJanelaAtiva;
  final bool monitorQualidade;
  final bool somDesativado;
  final bool copiarArquivos;
  final bool areaTransferenciaDesabilitada;
  final bool bloquearAoFim;
  final bool todasAsTelas;
  final bool modoPrivacidade;
  final bool privacidadeSuportada;

  const VdEstadoExibicao({
    this.estilo = VdEstiloVisualizacaoSessao.adaptada,
    this.escalaPersonalizada = 1,
    this.rolagem = VdEstiloRolagemSessao.automatica,
    this.espessuraBorda = 8,
    this.qualidade = VdQualidadeImagemSessao.equilibrada,
    this.codec = VdCodecVideo.automatico,
    this.mostrarCursorRemoto = true,
    this.seguirCursorRemoto = false,
    this.seguirJanelaAtiva = false,
    this.monitorQualidade = false,
    this.somDesativado = false,
    this.copiarArquivos = true,
    this.areaTransferenciaDesabilitada = false,
    this.bloquearAoFim = false,
    this.todasAsTelas = false,
    this.modoPrivacidade = false,
    this.privacidadeSuportada = false,
  });
}

/// O controle de escala só abre no estilo personalizado e o
/// modo privacidade só entra quando o outro lado suporta.
bool vdMostrarControleEscala(VdEstadoExibicao e) {
  return e.estilo == VdEstiloVisualizacaoSessao.personalizada;
}

bool vdPrivacidadeDisponivel(VdEstadoExibicao e) => e.privacidadeSuportada;

/// Painel do assistente dentro da sessão (§3.8): estado real,
/// pedido do prestador, Ativar/Parar e log que atualiza sozinho.
/// Sem o companheiro instalado, mostra não configurado.
class VdPainelAssistenteSessao extends StatelessWidget {
  final bool configurado;
  final TextEditingController? controladorPedido;
  final List<String> linhasLog;
  final VoidCallback? onAtivar;
  final VoidCallback? onParar;
  final VoidCallback? onEnviarPedido;

  const VdPainelAssistenteSessao({
    super.key,
    required this.configurado,
    this.controladorPedido,
    this.linhasLog = const <String>[],
    this.onAtivar,
    this.onParar,
    this.onEnviarPedido,
  });

  @override
  Widget build(BuildContext context) {
    if (!configurado) {
      return const VdCard(
        child: Text('Assistente não configurado'),
      );
    }
    return VdCard(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          TextField(
            controller: controladorPedido,
            decoration: const InputDecoration(
              labelText: 'Pedido pro assistente',
            ),
          ),
          const SizedBox(height: VdEspacamentos.p),
          Row(
            children: <Widget>[
              ElevatedButton(onPressed: onAtivar, child: const Text('Ativar')),
              const SizedBox(width: VdEspacamentos.p),
              OutlinedButton(onPressed: onParar, child: const Text('Parar')),
              const SizedBox(width: VdEspacamentos.p),
              TextButton(
                onPressed: onEnviarPedido,
                child: const Text('Enviar pedido'),
              ),
            ],
          ),
          const SizedBox(height: VdEspacamentos.p),
          Container(
            constraints: const BoxConstraints(maxHeight: 160),
            child: ListView(
              shrinkWrap: true,
              children: <Widget>[
                for (final String linha in linhasLog) Text(linha),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

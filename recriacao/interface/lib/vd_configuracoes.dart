import 'package:flutter/material.dart';

import 'vd_componentes.dart';
import 'vd_tokens.dart';

/// Configurações recriadas (ESPEC-05, passo 5 da interface, §3.5).
///
/// Página de configurações do desktop: abas horizontais com
/// sublinhado lima na ordem Geral, Segurança, Rede, Exibição,
/// Conta, Impressora e Sobre, conteúdo em cards largos e trava de
/// cadeado nas abas sensíveis quando o app está instalado.
///
/// Código novo, escrito a partir da especificação. Nenhuma função,
/// opção ou chamada do produto atual é alterada por este arquivo:
/// ele é a camada de configurações da recriação, ainda não ligada
/// às telas reais. Quem chama fornece os valores atuais e recebe
/// cada mudança por callback; este arquivo não lê nem grava opção
/// nenhuma, não muda servidor, porta ou protocolo na aba Rede e
/// mostra na aba Conta o estado real: o servidor open source não
/// tem backend de contas.

/// Aba da página de configurações, na ordem da especificação.
enum VdAbaConfiguracao {
  geral,
  seguranca,
  rede,
  exibicao,
  conta,
  impressora,
  sobre,
}

extension VdAbaConfiguracaoRotulo on VdAbaConfiguracao {
  String get rotulo => switch (this) {
        VdAbaConfiguracao.geral => 'Geral',
        VdAbaConfiguracao.seguranca => 'Segurança',
        VdAbaConfiguracao.rede => 'Rede',
        VdAbaConfiguracao.exibicao => 'Exibição',
        VdAbaConfiguracao.conta => 'Conta',
        VdAbaConfiguracao.impressora => 'Impressora',
        VdAbaConfiguracao.sobre => 'Sobre',
      };

  /// Abas com trava própria: Segurança e Rede.
  bool get temTrava =>
      this == VdAbaConfiguracao.seguranca || this == VdAbaConfiguracao.rede;

  /// A aba Impressora só existe no Windows.
  bool get somenteWindows => this == VdAbaConfiguracao.impressora;

  String get textoDesbloquear => switch (this) {
        VdAbaConfiguracao.seguranca =>
          'Desbloquear configurações de segurança',
        VdAbaConfiguracao.rede => 'Desbloquear configurações de rede',
        _ => 'Desbloquear',
      };
}

/// Abas que a página mostra de verdade: sem Impressora fora do
/// Windows, ordem da especificação sempre preservada.
List<VdAbaConfiguracao> vdAbasVisiveis({required bool windows}) {
  return VdAbaConfiguracao.values
      .where((VdAbaConfiguracao a) => windows || !a.somenteWindows)
      .toList(growable: false);
}

/// A aba está bloqueada? Só trava com o app instalado, só nas abas
/// com trava e só enquanto ninguém desbloqueou.
bool vdAbaBloqueada({
  required VdAbaConfiguracao aba,
  required bool instalado,
  required bool desbloqueada,
}) {
  return instalado && aba.temTrava && !desbloqueada;
}

/// Perfil de permissões da aba Segurança.
enum VdPerfilPermissao { personalizado, acessoTotal, compartilharTela }

extension VdPerfilPermissaoRotulo on VdPerfilPermissao {
  String get rotulo => switch (this) {
        VdPerfilPermissao.personalizado => 'Personalizado',
        VdPerfilPermissao.acessoTotal => 'Acesso total',
        VdPerfilPermissao.compartilharTela => 'Compartilhar tela',
      };
}

/// Uma permissão do perfil, na ordem da especificação.
class VdPermissaoDef {
  final String id;
  final String rotulo;
  final bool somenteWindows;
  const VdPermissaoDef(this.id, this.rotulo, {this.somenteWindows = false});
}

/// As 13 permissões do perfil personalizado, em duas colunas.
const List<VdPermissaoDef> vdPermissoes = <VdPermissaoDef>[
  VdPermissaoDef('teclado_mouse', 'Teclado e mouse'),
  VdPermissaoDef('impressora_remota', 'Impressora remota',
      somenteWindows: true),
  VdPermissaoDef('area_transferencia', 'Área de transferência'),
  VdPermissaoDef('transferencia_arquivos', 'Transferência de arquivos'),
  VdPermissaoDef('audio', 'Áudio'),
  VdPermissaoDef('camera', 'Câmera'),
  VdPermissaoDef('terminal', 'Terminal'),
  VdPermissaoDef('tunelamento', 'Tunelamento'),
  VdPermissaoDef('reiniciar_remoto', 'Reiniciar remotamente'),
  VdPermissaoDef('gravar_sessao', 'Gravar sessão'),
  VdPermissaoDef('bloquear_entrada', 'Bloquear entrada',
      somenteWindows: true),
  VdPermissaoDef('modo_privacidade', 'Modo privacidade'),
  VdPermissaoDef('alterar_config_remota',
      'Permitir alteração remota das configurações'),
];

/// Permissões visíveis nesta plataforma.
List<VdPermissaoDef> vdPermissoesVisiveis({required bool windows}) {
  return vdPermissoes
      .where((VdPermissaoDef p) => windows || !p.somenteWindows)
      .toList(growable: false);
}

/// Permissões que valem de verdade: nos perfis prontos os switches
/// são forçados (tudo ligado no acesso total, tudo desligado no
/// compartilhar tela, que é só ver); no personalizado vale o mapa
/// que a pessoa montou, faltando chave vale desligado.
Map<String, bool> vdPermissoesEfetivas({
  required VdPerfilPermissao perfil,
  Map<String, bool> personalizadas = const <String, bool>{},
}) {
  return <String, bool>{
    for (final VdPermissaoDef p in vdPermissoes)
      p.id: switch (perfil) {
        VdPerfilPermissao.acessoTotal => true,
        VdPerfilPermissao.compartilharTela => false,
        VdPerfilPermissao.personalizado => personalizadas[p.id] ?? false,
      },
  };
}

/// Os switches de permissão podem mexer? Precisa de perfil
/// personalizado e da aba desbloqueada.
bool vdPodeEditarPermissoes({
  required VdPerfilPermissao perfil,
  required bool bloqueada,
}) {
  return perfil == VdPerfilPermissao.personalizado && !bloqueada;
}

/// Modo de aprovação e método de verificação da senha.
enum VdModoAprovacao { senha, clique, ambos }

enum VdMetodoVerificacao { temporaria, permanente, ambas }

/// Estilo de visualização padrão das próximas sessões.
enum VdEstiloVisualizacao { original, adaptativo }

/// Estilo de rolagem; com bordas aparece a espessura da borda.
enum VdEstiloRolagem { automatico, barra, bordas }

/// Qualidade de imagem padrão; personalizada abre os controles finos.
enum VdQualidadeImagem { melhor, equilibrada, baixa, personalizada }

extension VdQualidadeImagemRotulo on VdQualidadeImagem {
  String get rotulo => switch (this) {
        VdQualidadeImagem.melhor => 'Melhor',
        VdQualidadeImagem.equilibrada => 'Equilibrada',
        VdQualidadeImagem.baixa => 'Baixa',
        VdQualidadeImagem.personalizada => 'Personalizada',
      };
}

/// Codec preferido; H264 e H265 só entram quando o hardware suporta.
enum VdCodecPreferido { automatico, vp8, vp9, av1, h264, h265 }

extension VdCodecPreferidoRotulo on VdCodecPreferido {
  String get rotulo => switch (this) {
        VdCodecPreferido.automatico => 'Automático',
        VdCodecPreferido.vp8 => 'VP8',
        VdCodecPreferido.vp9 => 'VP9',
        VdCodecPreferido.av1 => 'AV1',
        VdCodecPreferido.h264 => 'H264',
        VdCodecPreferido.h265 => 'H265',
      };
}

/// Codecs que a tela pode oferecer nesta máquina.
List<VdCodecPreferido> vdCodecsDisponiveis({required bool hardwareH26x}) {
  return VdCodecPreferido.values
      .where((VdCodecPreferido c) =>
          hardwareH26x ||
          (c != VdCodecPreferido.h264 && c != VdCodecPreferido.h265))
      .toList(growable: false);
}

bool vdMostraEspessuraBorda(VdEstiloRolagem estilo) =>
    estilo == VdEstiloRolagem.bordas;

bool vdMostraControlesQualidade(VdQualidadeImagem qualidade) =>
    qualidade == VdQualidadeImagem.personalizada;

/// O que fazer com um trabalho de impressão recebido.
enum VdModoImpressaoRecebida { descartar, padrao, selecionada }

bool vdSeletorImpressoraAtivo(VdModoImpressaoRecebida modo) =>
    modo == VdModoImpressaoRecebida.selecionada;

bool vdImpressaoAutomaticaAtiva(VdModoImpressaoRecebida modo) =>
    modo != VdModoImpressaoRecebida.descartar;

/// Estado encadeado do card de trabalhos enviados da impressora.
enum VdEstadoImpressora {
  semSuporte,
  clienteNaoInstalado,
  impressoraNaoInstalada,
  pronta,
}

extension VdEstadoImpressoraTexto on VdEstadoImpressora {
  String get texto => switch (this) {
        VdEstadoImpressora.semSuporte =>
          'Este sistema não tem suporte à impressora remota.',
        VdEstadoImpressora.clienteNaoInstalado =>
          'Instale o aplicativo pra usar a impressora remota.',
        VdEstadoImpressora.impressoraNaoInstalada =>
          'A impressora virtual ainda não foi instalada.',
        VdEstadoImpressora.pronta => 'Impressora pronta.',
      };

  bool get podeInstalar =>
      this == VdEstadoImpressora.impressoraNaoInstalada;
}

/// Estado resolvido a partir dos fatos reais, na ordem da cadeia.
VdEstadoImpressora vdResolverEstadoImpressora({
  required bool sistemaSuporta,
  required bool clienteInstalado,
  required bool impressoraInstalada,
}) {
  if (!sistemaSuporta) return VdEstadoImpressora.semSuporte;
  if (!clienteInstalado) return VdEstadoImpressora.clienteNaoInstalado;
  if (!impressoraInstalada) {
    return VdEstadoImpressora.impressoraNaoInstalada;
  }
  return VdEstadoImpressora.pronta;
}

/// Impressão digital pra tela Sobre: começo e fim visíveis, meio
/// mascarado. O valor completo só sai pelo botão de copiar.
String vdMascararImpressaoDigital(String valor) {
  final String limpo = valor.trim();
  if (limpo.length <= 8) return '••••••••';
  return '${limpo.substring(0, 4)}••••${limpo.substring(limpo.length - 4)}';
}

/// Tema escolhido na aba Geral.
enum VdTemaEscolha { claro, escuro, sistema }

extension VdTemaEscolhaRotulo on VdTemaEscolha {
  String get rotulo => switch (this) {
        VdTemaEscolha.claro => 'Claro',
        VdTemaEscolha.escuro => 'Escuro',
        VdTemaEscolha.sistema => 'Seguir o sistema',
      };
}

/// Barra de abas das configurações: sublinhado lima na aba atual.
class VdAbasConfiguracao extends StatelessWidget {
  final VdAbaConfiguracao atual;
  final bool windows;
  final ValueChanged<VdAbaConfiguracao> aoMudar;
  const VdAbasConfiguracao({
    super.key,
    required this.atual,
    required this.windows,
    required this.aoMudar,
  });

  @override
  Widget build(BuildContext context) {
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: <Widget>[
          for (final VdAbaConfiguracao aba
              in vdAbasVisiveis(windows: windows))
            InkWell(
              onTap: () => aoMudar(aba),
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: VdEspacamentos.m,
                  vertical: VdEspacamentos.p,
                ),
                decoration: BoxDecoration(
                  border: Border(
                    bottom: BorderSide(
                      color: aba == atual
                          ? VdCores.lima
                          : Colors.transparent,
                      width: 2,
                    ),
                  ),
                ),
                child: Text(
                  aba.rotulo,
                  style: TextStyle(
                    fontFamily: VdTipografia.familiaFonte,
                    fontSize: 14,
                    fontWeight:
                        aba == atual ? FontWeight.w700 : FontWeight.w500,
                    color: aba == atual
                        ? (dark ? VdCores.textoSobreEscuro : VdCores.textoEscuro)
                        : VdCores.textoSecundario,
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// Card largo de configuração com título, ação opcional no título
/// e faixa de trava quando a aba está bloqueada.
class VdCartaoConfiguracao extends StatelessWidget {
  final String titulo;
  final Widget? acaoTitulo;
  final bool bloqueado;
  final String textoDesbloquear;
  final VoidCallback? aoDesbloquear;
  final Widget child;
  const VdCartaoConfiguracao({
    super.key,
    required this.titulo,
    required this.child,
    this.acaoTitulo,
    this.bloqueado = false,
    this.textoDesbloquear = 'Desbloquear',
    this.aoDesbloquear,
  });

  @override
  Widget build(BuildContext context) {
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    return VdCard(
      dark: dark,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  titulo,
                  style: TextStyle(
                    fontFamily: VdTipografia.familiaFonte,
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: dark ? VdCores.textoSobreEscuro : VdCores.textoEscuro,
                  ),
                ),
              ),
              if (acaoTitulo != null) acaoTitulo!,
            ],
          ),
          if (bloqueado) ...<Widget>[
            const SizedBox(height: VdEspacamentos.m),
            Container(
              padding: const EdgeInsets.all(VdEspacamentos.m),
              decoration: BoxDecoration(
                color: VdCores.fundoBanner,
                borderRadius: VdRaios.campoBordas,
              ),
              child: Row(
                children: <Widget>[
                  const Icon(Icons.lock_outline,
                      size: 18, color: VdCores.textoEscuro),
                  const SizedBox(width: VdEspacamentos.p),
                  Expanded(
                    child: Text(
                      'Configurações bloqueadas neste aparelho.',
                      style: const TextStyle(
                        fontFamily: VdTipografia.familiaFonte,
                        fontSize: 13,
                        color: VdCores.textoEscuro,
                      ),
                    ),
                  ),
                  VdBotaoSecundario(
                    label: textoDesbloquear,
                    onPressed: aoDesbloquear,
                  ),
                ],
              ),
            ),
          ],
          const SizedBox(height: VdEspacamentos.m),
          Opacity(opacity: bloqueado ? 0.55 : 1, child: child),
        ],
      ),
    );
  }
}

/// Grade de permissões em duas colunas, com os switches forçados
/// e desabilitados fora do perfil personalizado.
class VdGradePermissoes extends StatelessWidget {
  final VdPerfilPermissao perfil;
  final Map<String, bool> personalizadas;
  final bool windows;
  final bool bloqueada;
  final void Function(String id, bool valor)? aoMudar;
  const VdGradePermissoes({
    super.key,
    required this.perfil,
    required this.personalizadas,
    required this.windows,
    this.bloqueada = false,
    this.aoMudar,
  });

  @override
  Widget build(BuildContext context) {
    final Map<String, bool> efetivas = vdPermissoesEfetivas(
      perfil: perfil,
      personalizadas: personalizadas,
    );
    final bool editavel =
        vdPodeEditarPermissoes(perfil: perfil, bloqueada: bloqueada);
    final List<VdPermissaoDef> visiveis =
        vdPermissoesVisiveis(windows: windows);
    return Wrap(
      spacing: VdEspacamentos.g,
      runSpacing: VdEspacamentos.p,
      children: <Widget>[
        for (final VdPermissaoDef p in visiveis)
          SizedBox(
            width: 260,
            child: VdSwitch(
              value: efetivas[p.id] ?? false,
              label: p.rotulo,
              onChanged: editavel && aoMudar != null
                  ? (bool v) => aoMudar!(p.id, v)
                  : null,
            ),
          ),
      ],
    );
  }
}

/// Cartões visuais de tema da aba Geral: claro, escuro e sistema,
/// cada um com uma miniatura desenhada nas cores vd.
class VdCartaoTema extends StatelessWidget {
  final VdTemaEscolha escolha;
  final ValueChanged<VdTemaEscolha> aoMudar;
  const VdCartaoTema({
    super.key,
    required this.escolha,
    required this.aoMudar,
  });

  Widget _miniatura(VdTemaEscolha tema) {
    final Color fundo = switch (tema) {
      VdTemaEscolha.claro => VdCores.fundoConteudo,
      VdTemaEscolha.escuro => VdCores.petroleo,
      VdTemaEscolha.sistema => VdCores.fundoConteudo,
    };
    final Color barra = switch (tema) {
      VdTemaEscolha.claro => VdCores.petroleo,
      VdTemaEscolha.escuro => VdCores.petroleoProfundo,
      VdTemaEscolha.sistema => VdCores.petroleo,
    };
    return Container(
      height: 56,
      decoration: BoxDecoration(
        color: fundo,
        borderRadius: VdRaios.campoBordas,
        border: Border.all(color: VdCores.borda),
      ),
      child: Row(
        children: <Widget>[
          Container(
            width: 26,
            decoration: BoxDecoration(
              color: barra,
              borderRadius: const BorderRadius.only(
                topLeft: Radius.circular(VdRaios.campo),
                bottomLeft: Radius.circular(VdRaios.campo),
              ),
            ),
          ),
          if (tema == VdTemaEscolha.sistema)
            Expanded(child: Container(color: VdCores.petroleo))
          else
            const Expanded(child: SizedBox()),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Row(
      children: <Widget>[
        for (final VdTemaEscolha tema in VdTemaEscolha.values)
          Expanded(
            child: Padding(
              padding: const EdgeInsets.only(right: VdEspacamentos.p),
              child: InkWell(
                onTap: () => aoMudar(tema),
                borderRadius: VdRaios.campoBordas,
                child: Container(
                  padding: const EdgeInsets.all(VdEspacamentos.p),
                  decoration: BoxDecoration(
                    borderRadius: VdRaios.campoBordas,
                    border: Border.all(
                      color: tema == escolha
                          ? VdCores.lima
                          : VdCores.borda,
                      width: tema == escolha ? 2 : 1,
                    ),
                  ),
                  child: Column(
                    children: <Widget>[
                      _miniatura(tema),
                      const SizedBox(height: VdEspacamentos.p),
                      Text(
                        tema.rotulo,
                        style: const TextStyle(
                          fontFamily: VdTipografia.familiaFonte,
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: VdCores.textoEscuro,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}

/// Linha simples de navegação da aba Rede: abre o diálogo ligado
/// (servidores ou proxy) por callback de quem chama.
class VdLinhaNavegacaoConfig extends StatelessWidget {
  final String titulo;
  final String? detalhe;
  final VoidCallback? aoTocar;
  const VdLinhaNavegacaoConfig({
    super.key,
    required this.titulo,
    this.detalhe,
    this.aoTocar,
  });

  @override
  Widget build(BuildContext context) {
    return ListTile(
      contentPadding: EdgeInsets.zero,
      title: Text(
        titulo,
        style: const TextStyle(
          fontFamily: VdTipografia.familiaFonte,
          fontSize: 14,
          fontWeight: FontWeight.w600,
          color: VdCores.textoEscuro,
        ),
      ),
      subtitle: detalhe == null
          ? null
          : Text(
              detalhe!,
              style: const TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 12,
                color: VdCores.textoSecundario,
              ),
            ),
      trailing: const Icon(Icons.chevron_right,
          size: 20, color: VdCores.textoSecundario),
      onTap: aoTocar,
    );
  }
}

/// Slider de velocidade do trackpad com porcentagem sincronizada.
class VdSliderPorcentagem extends StatelessWidget {
  final double valor;
  final ValueChanged<double>? aoMudar;
  const VdSliderPorcentagem({
    super.key,
    required this.valor,
    this.aoMudar,
  });

  @override
  Widget build(BuildContext context) {
    final double seguro = valor.clamp(0, 200).toDouble();
    return Row(
      children: <Widget>[
        Expanded(
          child: Slider(
            value: seguro,
            min: 0,
            max: 200,
            activeColor: VdCores.lima,
            onChanged: aoMudar,
          ),
        ),
        SizedBox(
          width: 56,
          child: Text(
            '${seguro.round()}%',
            textAlign: TextAlign.right,
            style: const TextStyle(
              fontFamily: VdTipografia.familiaFonte,
              fontSize: 13,
              fontWeight: FontWeight.w600,
              color: VdCores.textoEscuro,
              fontFeatures: VdTipografia.algarismosTabulares,
            ),
          ),
        ),
      ],
    );
  }
}

/// Conteúdo da aba Conta: estado real, sem prometer login que o
/// servidor open source não sustenta.
class VdConteudoConta extends StatelessWidget {
  final String? nomeExibicao;
  final String? usuario;
  final VoidCallback? aoEntrar;
  final VoidCallback? aoSair;
  const VdConteudoConta({
    super.key,
    this.nomeExibicao,
    this.usuario,
    this.aoEntrar,
    this.aoSair,
  });

  bool get conectado => usuario != null && usuario!.isNotEmpty;

  @override
  Widget build(BuildContext context) {
    if (!conectado) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          const Text(
            'Não conectado',
            style: TextStyle(
              fontFamily: VdTipografia.familiaFonte,
              fontSize: 14,
              color: VdCores.textoEscuro,
            ),
          ),
          const SizedBox(height: VdEspacamentos.p),
          const Text(
            'O servidor atual não tem contas. Entrar só funciona '
            'com um servidor que ofereça esse serviço.',
            style: TextStyle(
              fontFamily: VdTipografia.familiaFonte,
              fontSize: 12,
              color: VdCores.textoSecundario,
            ),
          ),
          const SizedBox(height: VdEspacamentos.m),
          VdBotaoPrimario(label: 'Entrar', onPressed: aoEntrar),
        ],
      );
    }
    return Row(
      children: <Widget>[
        const CircleAvatar(
          backgroundColor: VdCores.petroleo,
          foregroundColor: VdCores.textoSobreEscuro,
          child: Icon(Icons.person_outline, size: 20),
        ),
        const SizedBox(width: VdEspacamentos.m),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Text(
                nomeExibicao ?? usuario!,
                style: const TextStyle(
                  fontFamily: VdTipografia.familiaFonte,
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: VdCores.textoEscuro,
                ),
              ),
              Text(
                usuario!,
                style: const TextStyle(
                  fontFamily: VdTipografia.familiaFonte,
                  fontSize: 12,
                  color: VdCores.textoSecundario,
                ),
              ),
            ],
          ),
        ),
        VdBotaoSecundario(label: 'Sair', onPressed: aoSair),
      ],
    );
  }
}

/// Conteúdo da aba Sobre, com a atribuição que a licença exige.
class VdConteudoSobre extends StatelessWidget {
  final String versao;
  final String dataBuild;
  final String impressaoDigital;
  final String idDispositivo;
  final VoidCallback? aoCopiarImpressao;
  final VoidCallback? aoAbrirWebsite;
  final VoidCallback? aoAbrirPrivacidade;
  const VdConteudoSobre({
    super.key,
    required this.versao,
    required this.dataBuild,
    required this.impressaoDigital,
    required this.idDispositivo,
    this.aoCopiarImpressao,
    this.aoAbrirWebsite,
    this.aoAbrirPrivacidade,
  });

  Widget _linha(String rotulo, String valor, {Widget? acao}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: VdEspacamentos.pp),
      child: Row(
        children: <Widget>[
          SizedBox(
            width: 150,
            child: Text(
              rotulo,
              style: const TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 13,
                color: VdCores.textoSecundario,
              ),
            ),
          ),
          Expanded(
            child: Text(
              valor,
              style: const TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: VdCores.textoEscuro,
                fontFeatures: VdTipografia.algarismosTabulares,
              ),
            ),
          ),
          if (acao != null) acao,
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        const Text(
          'Virtux Desk',
          style: TextStyle(
            fontFamily: VdTipografia.familiaFonte,
            fontSize: 22,
            fontWeight: FontWeight.w800,
            color: VdCores.petroleo,
          ),
        ),
        const SizedBox(height: VdEspacamentos.m),
        _linha('Versão', versao),
        _linha('Data da build', dataBuild),
        _linha(
          'Impressão digital',
          vdMascararImpressaoDigital(impressaoDigital),
          acao: IconButton(
            icon: const Icon(Icons.content_copy, size: 18),
            tooltip: 'Copiar',
            onPressed: aoCopiarImpressao,
          ),
        ),
        _linha('ID do dispositivo', idDispositivo),
        const SizedBox(height: VdEspacamentos.m),
        Row(
          children: <Widget>[
            TextButton(
              onPressed: aoAbrirWebsite,
              child: const Text('Website'),
            ),
            TextButton(
              onPressed: aoAbrirPrivacidade,
              child: const Text('Privacidade'),
            ),
          ],
        ),
        const SizedBox(height: VdEspacamentos.g),
        const Text(
          'Baseado no RustDesk',
          style: TextStyle(
            fontFamily: VdTipografia.familiaFonte,
            fontSize: 12,
            color: VdCores.textoSecundario,
          ),
        ),
      ],
    );
  }
}

/// Página de configurações completa: abas no topo e o conteúdo da
/// aba atual em rolagem, dentro de cards largos.
class VdPaginaConfiguracoes extends StatelessWidget {
  final VdAbaConfiguracao abaAtual;
  final bool windows;
  final ValueChanged<VdAbaConfiguracao> aoMudarAba;
  final Widget conteudo;
  const VdPaginaConfiguracoes({
    super.key,
    required this.abaAtual,
    required this.windows,
    required this.aoMudarAba,
    required this.conteudo,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        VdAbasConfiguracao(
          atual: abaAtual,
          windows: windows,
          aoMudar: aoMudarAba,
        ),
        const Divider(height: 1),
        Expanded(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(VdEspacamentos.g),
            child: conteudo,
          ),
        ),
      ],
    );
  }
}

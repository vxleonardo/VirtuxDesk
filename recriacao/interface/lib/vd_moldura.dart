import 'package:flutter/material.dart';

import 'vd_componentes.dart';
import 'vd_sidebar.dart';
import 'vd_tokens.dart';

/// Moldura do app recriado (ESPEC-05, passo 2 da interface).
///
/// Junta as peças que toda tela desktop compartilha: a sidebar
/// petróleo à esquerda, o cabeçalho do conteúdo com breadcrumb,
/// título e linha de status do serviço, e a área de conteúdo clara
/// à direita. No modo somente entrada (incoming-only) a sidebar some
/// e o conteúdo fica centrado, como pede a especificação da home.
///
/// Código novo, escrito a partir da especificação. Nenhuma função,
/// opção ou chamada do produto atual é alterada por este arquivo:
/// ele é a moldura da recriação, ainda não ligada às telas reais.

/// Aba de peers da página de dispositivos.
enum VdAbaPar { recentes, favoritos, descobertos, catalogo, grupos }

extension VdAbaParRotulo on VdAbaPar {
  String get label => switch (this) {
        VdAbaPar.recentes => 'Recentes',
        VdAbaPar.favoritos => 'Favoritos',
        VdAbaPar.descobertos => 'Descobertos',
        VdAbaPar.catalogo => 'Catálogo de endereços',
        VdAbaPar.grupos => 'Grupos',
      };
}

/// Aba que a página de peers abre quando o prestador troca de seção
/// na sidebar. Início não tem aba própria e cai em Recentes;
/// Configurações também não, e devolve null pra tela decidir.
VdAbaPar? vdAbaParParaSecaoSidebar(int selectedIndex) {
  return switch (selectedIndex) {
    0 => VdAbaPar.recentes,
    1 => VdAbaPar.recentes,
    2 => VdAbaPar.favoritos,
    _ => null,
  };
}

/// Índice da aba que passa a ficar ativa depois de fechar uma aba
/// de janela. Fechar uma aba à esquerda desloca a ativa; fechar a
/// própria ativa escolhe a vizinha da direita, ou a da esquerda
/// quando era a última. Devolve -1 quando não sobra nenhuma aba.
int vdIndiceAposFecharAba({
  required int totalAntes,
  required int fechada,
  required int ativaAntes,
}) {
  final int totalDepois = totalAntes - 1;
  if (totalDepois <= 0) return -1;
  if (fechada < ativaAntes) return ativaAntes - 1;
  if (fechada == ativaAntes) {
    return fechada < totalDepois ? fechada : totalDepois - 1;
  }
  return ativaAntes;
}

/// Texto curto do status do serviço, o mesmo nos dois lugares em
/// que a moldura o mostra (rodapé da sidebar e cabeçalho).
String vdTextoStatusServico(VdStatusServico status) {
  return switch (status) {
    VdStatusServico.naoPronto => 'Serviço parado',
    VdStatusServico.conectando => 'Conectando',
    VdStatusServico.pronto => 'Pronto para conexões',
  };
}

Color vdCorStatusServico(VdStatusServico status) {
  return switch (status) {
    VdStatusServico.naoPronto => VdCores.erro,
    VdStatusServico.conectando => VdCores.aviso,
    VdStatusServico.pronto => VdCores.lima,
  };
}

/// Uma aba de janela de sessão: várias sessões do mesmo tipo
/// dividem a mesma janela, cada uma na sua aba.
class VdAbaJanela {
  final String id;
  final String label;
  final IconData? icon;
  final bool closable;

  const VdAbaJanela({
    required this.id,
    required this.label,
    this.icon,
    this.closable = true,
  });
}

/// Barra de abas de janela vd.
///
/// A aba ativa ganha texto forte e o sublinhado verde da marca; as
/// outras ficam em texto secundário. O X só aparece em aba que pode
/// fechar. Troca de aba usa a duração de aba do sistema (180 ms).
class VdBarraAbasJanela extends StatelessWidget {
  final List<VdAbaJanela> tabs;
  final String? activeId;
  final ValueChanged<String> onSelect;
  final ValueChanged<String>? onClose;
  final bool dark;

  const VdBarraAbasJanela({
    super.key,
    required this.tabs,
    required this.activeId,
    required this.onSelect,
    this.onClose,
    this.dark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color idle = dark ? VdCores.textoSobreEscuro : VdCores.textoSecundario;
    return Container(
      height: 40,
      decoration: BoxDecoration(
        color: dark ? VdCores.superficieEscura : VdCores.superficie,
        border: Border(
          bottom: BorderSide(
            color: dark ? VdCores.petroleoClaro : VdCores.borda,
          ),
        ),
      ),
      child: Row(
        children: <Widget>[
          for (final VdAbaJanela tab in tabs)
            InkWell(
              onTap: () => onSelect(tab.id),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 12),
                decoration: BoxDecoration(
                  border: Border(
                    bottom: BorderSide(
                      color: tab.id == activeId
                          ? VdCores.lima
                          : Colors.transparent,
                      width: 2,
                    ),
                  ),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: <Widget>[
                    if (tab.icon != null) ...<Widget>[
                      Icon(
                        tab.icon,
                        size: 16,
                        color: tab.id == activeId
                            ? (dark ? VdCores.textoSobreEscuro : VdCores.textoEscuro)
                            : idle,
                      ),
                      const SizedBox(width: 6),
                    ],
                    AnimatedDefaultTextStyle(
                      duration: VdDuracoes.trocaAba,
                      style: TextStyle(
                        fontFamily: VdTipografia.familiaFonte,
                        fontSize: 13,
                        fontWeight: tab.id == activeId
                            ? FontWeight.w700
                            : FontWeight.w500,
                        color: tab.id == activeId
                            ? (dark ? VdCores.textoSobreEscuro : VdCores.textoEscuro)
                            : idle,
                      ),
                      child: Text(tab.label),
                    ),
                    if (tab.closable && onClose != null) ...<Widget>[
                      const SizedBox(width: 6),
                      InkWell(
                        onTap: () => onClose!(tab.id),
                        borderRadius: VdRaios.campoBordas,
                        child: Icon(Icons.close, size: 14, color: idle),
                      ),
                    ],
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// Cabeçalho do conteúdo: breadcrumb em cima, título da seção e a
/// linha de status do serviço que atualiza sozinha (quem chama
/// reconstrói a moldura quando o status muda).
class VdCabecalhoConteudo extends StatelessWidget {
  final List<String> breadcrumb;
  final String title;
  final VdStatusServico status;
  final ValueChanged<int>? onBreadcrumbTap;
  final Widget? trailing;

  const VdCabecalhoConteudo({
    super.key,
    required this.breadcrumb,
    required this.title,
    required this.status,
    this.onBreadcrumbTap,
    this.trailing,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(
        VdEspacamentos.gg,
        VdEspacamentos.g,
        VdEspacamentos.gg,
        VdEspacamentos.m,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          if (breadcrumb.isNotEmpty)
            VdBreadcrumb(items: breadcrumb, onTap: onBreadcrumbTap),
          const SizedBox(height: VdEspacamentos.pp),
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  title,
                  style: Theme.of(context).textTheme.headlineSmall,
                ),
              ),
              if (trailing != null) trailing!,
            ],
          ),
          const SizedBox(height: VdEspacamentos.pp),
          Row(
            children: <Widget>[
              Container(
                width: 8,
                height: 8,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: vdCorStatusServico(status),
                ),
              ),
              const SizedBox(width: VdEspacamentos.p),
              Text(
                vdTextoStatusServico(status),
                style: TextStyle(
                  fontFamily: VdTipografia.familiaFonte,
                  fontSize: 12.5,
                  fontWeight: FontWeight.w600,
                  color: VdCores.textoSecundario,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Página de abas de peers: Recentes, Favoritos, Descobertos,
/// Catálogo de endereços e Grupos, com sublinhado verde na ativa e
/// a contagem de cada aba quando ela é informada. O conteúdo da aba
/// é do chamador; aqui mora só a moldura das abas.
class VdAbasPar extends StatelessWidget {
  final VdAbaPar selected;
  final ValueChanged<VdAbaPar> onSelect;
  final Map<VdAbaPar, int> counts;
  final Widget child;

  const VdAbasPar({
    super.key,
    required this.selected,
    required this.onSelect,
    required this.child,
    this.counts = const <VdAbaPar, int>{},
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: <Widget>[
        Container(
          decoration: const BoxDecoration(
            border: Border(bottom: BorderSide(color: VdCores.borda)),
          ),
          child: Row(
            children: <Widget>[
              for (final VdAbaPar tab in VdAbaPar.values)
                InkWell(
                  onTap: () => onSelect(tab),
                  child: Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 14,
                      vertical: 10,
                    ),
                    decoration: BoxDecoration(
                      border: Border(
                        bottom: BorderSide(
                          color: tab == selected
                              ? VdCores.lima
                              : Colors.transparent,
                          width: 2,
                        ),
                      ),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: <Widget>[
                        Text(
                          tab.label,
                          style: TextStyle(
                            fontFamily: VdTipografia.familiaFonte,
                            fontSize: 13.5,
                            fontWeight: tab == selected
                                ? FontWeight.w700
                                : FontWeight.w500,
                            color: tab == selected
                                ? VdCores.textoEscuro
                                : VdCores.textoSecundario,
                          ),
                        ),
                        if (counts[tab] != null) ...<Widget>[
                          const SizedBox(width: 6),
                          Text(
                            '${counts[tab]}',
                            style: const TextStyle(
                              fontFamily: VdTipografia.familiaFonte,
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: VdCores.textoSecundario,
                              fontFeatures: VdTipografia.algarismosTabulares,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
            ],
          ),
        ),
        Expanded(child: child),
      ],
    );
  }
}

/// Moldura completa do app desktop.
///
/// Com sidebar: sidebar compartilhada à esquerda e, à direita, o
/// cabeçalho do conteúdo sobre a área clara. Sem sidebar
/// ([incomingOnly]): layout simples e centrado, centrado no cartão
/// do próprio dispositivo, como a home de quem só recebe conexão.
class VdAppFrame extends StatelessWidget {
  final int selectedIndex;
  final ValueChanged<int> onSelect;
  final VdStatusServico status;
  final Widget logo;
  final List<String> breadcrumb;
  final String title;
  final Widget child;
  final bool incomingOnly;
  final Widget? headerTrailing;
  final ValueChanged<int>? onBreadcrumbTap;

  const VdAppFrame({
    super.key,
    required this.selectedIndex,
    required this.onSelect,
    required this.status,
    required this.logo,
    required this.breadcrumb,
    required this.title,
    required this.child,
    this.incomingOnly = false,
    this.headerTrailing,
    this.onBreadcrumbTap,
  });

  @override
  Widget build(BuildContext context) {
    final Widget content = ColoredBox(
      color: VdCores.fundoConteudo,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          VdCabecalhoConteudo(
            breadcrumb: breadcrumb,
            title: title,
            status: status,
            onBreadcrumbTap: onBreadcrumbTap,
            trailing: headerTrailing,
          ),
          Expanded(child: child),
        ],
      ),
    );
    if (incomingOnly) {
      return ColoredBox(
        color: VdCores.fundoConteudo,
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 520),
            child: content,
          ),
        ),
      );
    }
    return Row(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: <Widget>[
        VdSidebar(
          selectedIndex: selectedIndex,
          onSelect: onSelect,
          status: status,
          logo: logo,
        ),
        Expanded(child: content),
      ],
    );
  }
}

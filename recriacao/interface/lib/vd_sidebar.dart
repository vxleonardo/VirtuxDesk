import 'package:flutter/material.dart';

import 'vd_tokens.dart';

/// Estado do serviço local mostrado no rodapé da sidebar.
enum VdServiceStatus { notReady, connecting, ready }

/// Um item de navegação da sidebar vd.
class VdSidebarItem {
  final IconData icon;
  final String label;

  const VdSidebarItem({required this.icon, required this.label});
}

/// Barra lateral petróleo do Virtux Desk.
///
/// Fica fixa à esquerda: logo no topo, itens de navegação no meio
/// (o ativo ganha fundo petróleo claro e a bolinha verde da marca)
/// e o status do serviço no rodapé.
class VdSidebar extends StatelessWidget {
  /// Índice do item selecionado.
  final int selectedIndex;

  /// Chamado com o índice do item tocado.
  final ValueChanged<int> onSelect;

  /// Estado atual do serviço local.
  final VdServiceStatus status;

  /// Widget da logo exibido no topo (o hospedeiro passa o asset).
  final Widget logo;

  /// Itens de navegação. O padrão é o conjunto da home desktop.
  final List<VdSidebarItem> items;

  const VdSidebar({
    super.key,
    required this.selectedIndex,
    required this.onSelect,
    required this.status,
    required this.logo,
    this.items = const <VdSidebarItem>[
      VdSidebarItem(icon: Icons.home_rounded, label: 'Início'),
      VdSidebarItem(icon: Icons.devices_rounded, label: 'Dispositivos'),
      VdSidebarItem(icon: Icons.star_rounded, label: 'Favoritos'),
      VdSidebarItem(icon: Icons.settings_rounded, label: 'Configurações'),
    ],
  });

  /// Largura padrão da sidebar aberta.
  static const double width = 232;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: width,
      color: VdColors.petrol,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 12),
            child: Align(alignment: Alignment.centerLeft, child: logo),
          ),
          const SizedBox(height: VdSpacing.sm),
          for (int i = 0; i < items.length; i++)
            _VdSidebarTile(
              item: items[i],
              active: i == selectedIndex,
              onTap: () => onSelect(i),
            ),
          const Spacer(),
          _VdStatusFooter(status: status),
        ],
      ),
    );
  }
}

class _VdSidebarTile extends StatelessWidget {
  final VdSidebarItem item;
  final bool active;
  final VoidCallback onTap;

  const _VdSidebarTile({
    required this.item,
    required this.active,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final Color foreground = active
        ? VdColors.textOnDark
        : VdColors.textOnDark.withValues(alpha: 0.72);
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 2),
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: onTap,
          borderRadius: VdRadius.fieldAll,
          hoverColor: VdColors.petrolLight.withValues(alpha: 0.55),
          child: AnimatedContainer(
            duration: VdDurations.hover,
            padding:
                const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            decoration: BoxDecoration(
              color: active ? VdColors.petrolLight : Colors.transparent,
              borderRadius: VdRadius.fieldAll,
            ),
            child: Row(
              children: <Widget>[
                Container(
                  width: 6,
                  height: 6,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: active ? VdColors.lime : Colors.transparent,
                  ),
                ),
                const SizedBox(width: 10),
                Icon(item.icon, size: 20, color: foreground),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    item.label,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontFamily: VdType.fontFamily,
                      fontSize: 14,
                      fontWeight:
                          active ? FontWeight.w700 : FontWeight.w500,
                      color: foreground,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _VdStatusFooter extends StatelessWidget {
  final VdServiceStatus status;

  const _VdStatusFooter({required this.status});

  @override
  Widget build(BuildContext context) {
    final (Color dot, String text) = switch (status) {
      VdServiceStatus.notReady => (VdColors.error, 'Serviço parado'),
      VdServiceStatus.connecting => (VdColors.warn, 'Conectando'),
      VdServiceStatus.ready => (VdColors.lime, 'Pronto para conexões'),
    };
    return Container(
      padding: const EdgeInsets.fromLTRB(20, 14, 20, 16),
      decoration: const BoxDecoration(
        border: Border(
          top: BorderSide(color: VdColors.petrolLight),
        ),
      ),
      child: Row(
        children: <Widget>[
          Container(
            width: 8,
            height: 8,
            decoration: BoxDecoration(shape: BoxShape.circle, color: dot),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              text,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontFamily: VdType.fontFamily,
                fontSize: 12.5,
                fontWeight: FontWeight.w600,
                color: VdColors.textOnDark.withValues(alpha: 0.85),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

import 'package:flutter/material.dart';

import 'vd_tokens.dart';

/// Estado do serviço local mostrado no rodapé da sidebar.
enum VdStatusServico { notReady, connecting, ready }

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
  final VdStatusServico status;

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
      color: VdCores.petroleo,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 12),
            child: Align(alignment: Alignment.centerLeft, child: logo),
          ),
          const SizedBox(height: VdEspacamentos.p),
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
        ? VdCores.textoSobreEscuro
        : VdCores.textoSobreEscuro.withValues(alpha: 0.72);
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 2),
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: onTap,
          borderRadius: VdRaios.campoBordas,
          hoverColor: VdCores.petroleoClaro.withValues(alpha: 0.55),
          child: AnimatedContainer(
            duration: VdDuracoes.aoPassarMouse,
            padding:
                const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            decoration: BoxDecoration(
              color: active ? VdCores.petroleoClaro : Colors.transparent,
              borderRadius: VdRaios.campoBordas,
            ),
            child: Row(
              children: <Widget>[
                Container(
                  width: 6,
                  height: 6,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: active ? VdCores.lima : Colors.transparent,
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
                      fontFamily: VdTipografia.familiaFonte,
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
  final VdStatusServico status;

  const _VdStatusFooter({required this.status});

  @override
  Widget build(BuildContext context) {
    final (Color dot, String text) = switch (status) {
      VdStatusServico.naoPronto => (VdCores.erro, 'Serviço parado'),
      VdStatusServico.conectando => (VdCores.aviso, 'Conectando'),
      VdStatusServico.pronto => (VdCores.lima, 'Pronto para conexões'),
    };
    return Container(
      padding: const EdgeInsets.fromLTRB(20, 14, 20, 16),
      decoration: const BoxDecoration(
        border: Border(
          top: BorderSide(color: VdCores.petroleoClaro),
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
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 12.5,
                fontWeight: FontWeight.w600,
                color: VdCores.textoSobreEscuro.withValues(alpha: 0.85),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

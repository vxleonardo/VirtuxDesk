import 'package:flutter/material.dart';
import 'package:flutter_hbb/common.dart';
import 'package:flutter_hbb/consts.dart';
import 'package:flutter_hbb/models/state_model.dart';
import 'package:get/get.dart';

/// Section indexes understood by [VdSidebar]. Home, devices and favorites
/// are sections of the desktop home page; settings is its own page.
class VdSection {
  VdSection._();

  static const int home = 0;
  static const int devices = 1;
  static const int favorites = 2;
  static const int settings = -1;
}

/// Virtux Desk sidebar shared by the desktop home page and the settings
/// page (ETAPA 02 consolidation; in round 3 the sidebar only existed as a
/// private builder inside the home page).
///
/// The item of the current page/section is highlighted with
/// [MyTheme.vdPetrolLight] and a lime dot. The footer shows the real
/// service status from [stateGlobal.svcStatus], combined with the
/// 'stop-service' flag registered by the home page. In collapsed mode the
/// sidebar shrinks to an icon rail with tooltips.
class VdSidebar extends StatelessWidget {
  /// One of the [VdSection] values: the section/page currently shown.
  final int selectedIndex;

  /// Icon-only rail (narrow window).
  final bool collapsed;

  /// Whether to show the divider + service status footer.
  final bool showStatusFooter;

  /// Called with a [VdSection] home/devices/favorites index when one of
  /// those items is tapped.
  final void Function(int index)? onSectionTap;

  /// Called when the settings item is tapped. Null when already on the
  /// settings page (the item is then shown active and does nothing).
  final VoidCallback? onSettingsTap;

  const VdSidebar({
    Key? key,
    required this.selectedIndex,
    this.collapsed = false,
    this.showStatusFooter = true,
    this.onSectionTap,
    this.onSettingsTap,
  }) : super(key: key);

  /// Width of the expanded sidebar.
  static const double expandedWidth = 232;

  /// Width of the collapsed icon rail.
  static const double collapsedWidth = 64;

  bool get _svcStopped {
    if (Get.isRegistered<RxBool>(tag: 'stop-service')) {
      return Get.find<RxBool>(tag: 'stop-service').value;
    }
    return false;
  }

  Color _statusDotColor() {
    if (_svcStopped || stateGlobal.svcStatus.value == SvcStatus.connecting) {
      return kColorWarn;
    }
    return stateGlobal.svcStatus.value == SvcStatus.ready
        ? MyTheme.vdLime
        : MyTheme.vdError;
  }

  String _statusText() {
    if (_svcStopped) return translate('Service is not running');
    if (stateGlobal.svcStatus.value == SvcStatus.connecting) {
      return translate('connecting_status');
    }
    if (stateGlobal.svcStatus.value == SvcStatus.notReady) {
      return translate('not_ready_status');
    }
    return translate('Ready for connections');
  }

  @override
  Widget build(BuildContext context) {
    // Virtux Desk premium: the sidebar selection cross-fades in
    // 150 ms (instant when the system asks for reduced motion).
    final navAnimDuration = MediaQuery.of(context).disableAnimations
        ? Duration.zero
        : const Duration(milliseconds: 150);
    return Container(
      width: collapsed ? collapsedWidth : expandedWidth,
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [MyTheme.vdPetrol, MyTheme.vdPetrolDeep],
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildLogo(),
          const SizedBox(height: 16),
          _navItem(
            icon: Icons.home_outlined,
            label: translate('Home'),
            index: VdSection.home,
            animDuration: navAnimDuration,
            onTap: onSectionTap == null
                ? null
                : () => onSectionTap!(VdSection.home),
          ),
          _navItem(
            icon: Icons.monitor_outlined,
            label: translate('Devices'),
            index: VdSection.devices,
            animDuration: navAnimDuration,
            onTap: onSectionTap == null
                ? null
                : () => onSectionTap!(VdSection.devices),
          ),
          _navItem(
            icon: Icons.star_border,
            label: translate('Favorites'),
            index: VdSection.favorites,
            animDuration: navAnimDuration,
            onTap: onSectionTap == null
                ? null
                : () => onSectionTap!(VdSection.favorites),
          ),
          _navItem(
            icon: Icons.settings_outlined,
            label: translate('Settings'),
            index: VdSection.settings,
            animDuration: navAnimDuration,
            onTap: onSettingsTap,
          ),
          const Spacer(),
          if (showStatusFooter) _buildStatusFooter(),
        ],
      ),
    );
  }

  Widget _buildLogo() {
    if (collapsed) {
      return Padding(
        padding: const EdgeInsets.only(top: 20, bottom: 6),
        child: Center(child: loadIcon(34)),
      );
    }
    return Padding(
      padding: const EdgeInsets.fromLTRB(18, 20, 18, 6),
      child: Row(
        children: [
          loadIcon(34),
          const SizedBox(width: 10),
          const Text(
            kAppDisplayName,
            style: TextStyle(
              color: Colors.white,
              fontSize: 19,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }

  Widget _navItem({
    required IconData icon,
    required String label,
    required int index,
    VoidCallback? onTap,
    Duration animDuration = const Duration(milliseconds: 150),
  }) {
    final selected = selectedIndex == index;
    if (collapsed) {
      return Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
        child: Tooltip(
          message: label,
          waitDuration: const Duration(milliseconds: 350),
          child: InkWell(
            borderRadius: BorderRadius.circular(10),
            hoverColor: Colors.white.withOpacity(0.05),
            onTap: onTap,
            child: AnimatedContainer(
              duration: animDuration,
              curve: Curves.easeOut,
              height: 44,
              decoration: BoxDecoration(
                color: selected ? MyTheme.vdPetrolLight : null,
                borderRadius: BorderRadius.circular(10),
              ),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(icon, size: 21, color: Colors.white),
                  if (selected)
                    Container(
                      width: 5,
                      height: 5,
                      margin: const EdgeInsets.only(top: 3),
                      decoration: const BoxDecoration(
                        color: MyTheme.vdLime,
                        shape: BoxShape.circle,
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      );
    }
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 3),
      child: InkWell(
        borderRadius: BorderRadius.circular(10),
        hoverColor: Colors.white.withOpacity(0.05),
        onTap: onTap,
        child: AnimatedContainer(
          duration: animDuration,
          curve: Curves.easeOut,
          height: 44,
          padding: const EdgeInsets.symmetric(horizontal: 12),
          decoration: BoxDecoration(
            color: selected ? MyTheme.vdPetrolLight : null,
            borderRadius: BorderRadius.circular(10),
          ),
          child: Row(
            children: [
              if (selected)
                Container(
                  width: 7,
                  height: 7,
                  decoration: const BoxDecoration(
                    color: MyTheme.vdLime,
                    shape: BoxShape.circle,
                  ),
                ).marginOnly(right: 10),
              Icon(icon, size: 21, color: Colors.white),
              const SizedBox(width: 12),
              Text(
                label,
                style: TextStyle(
                  color: Colors.white,
                  fontSize: 15,
                  fontWeight: selected ? FontWeight.w600 : FontWeight.w400,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStatusFooter() {
    if (collapsed) {
      return Column(
        children: [
          const Divider(
            color: Colors.white24,
            indent: 12,
            endIndent: 12,
            height: 1,
          ),
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 14),
            child: Obx(() => Tooltip(
                  message: _statusText(),
                  waitDuration: const Duration(milliseconds: 350),
                  child: Container(
                    width: 10,
                    height: 10,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: _statusDotColor(),
                    ),
                  ),
                )),
          ),
        ],
      );
    }
    return Column(
      children: [
        const Divider(
          color: Colors.white24,
          indent: 18,
          endIndent: 18,
          height: 1,
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(18, 14, 18, 18),
          child: Obx(() => Row(
                children: [
                  Container(
                    width: 8,
                    height: 8,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: _statusDotColor(),
                    ),
                  ),
                  const SizedBox(width: 9),
                  Expanded(
                    child: Text(
                      _statusText(),
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 13.5,
                      ),
                    ),
                  ),
                ],
              )),
        ),
      ],
    );
  }
}

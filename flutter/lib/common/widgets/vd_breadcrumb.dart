import 'package:flutter/material.dart';
import 'package:flutter_hbb/common.dart';

/// One entry of a [VdBreadcrumb]. The first entry is usually the home
/// icon; the following entries are text labels separated by chevrons.
class VdCrumb {
  final String? label;
  final IconData? icon;
  final VoidCallback? onTap;

  const VdCrumb({this.label, this.icon, this.onTap});
}

/// Virtux Desk breadcrumb shared by the desktop home page and the
/// settings page (ETAPA 01 consolidation; in round 3 the breadcrumb was
/// duplicated in both pages). Entries are muted: [MyTheme.vdTextSecondary]
/// in the light theme, theme text with opacity in the dark theme.
class VdBreadcrumb extends StatelessWidget {
  final List<VdCrumb> crumbs;

  const VdBreadcrumb({required this.crumbs, Key? key}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final titleColor = isDark
        ? Theme.of(context).textTheme.titleLarge?.color
        : MyTheme.vdTextDark;
    final Color? mutedColor =
        isDark ? titleColor?.withOpacity(0.55) : MyTheme.vdTextSecondary;
    final children = <Widget>[];
    for (var i = 0; i < crumbs.length; i++) {
      final crumb = crumbs[i];
      if (i > 0) {
        children.add(Icon(Icons.chevron_right, size: 16, color: mutedColor));
      }
      Widget entry;
      if (crumb.icon != null) {
        entry = Icon(crumb.icon, size: 18, color: mutedColor);
      } else {
        entry = Text(
          crumb.label ?? '',
          style: TextStyle(fontSize: 13.5, color: mutedColor),
        );
      }
      if (crumb.onTap != null) {
        entry = InkWell(onTap: crumb.onTap, child: entry);
      }
      children.add(entry);
    }
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: children,
    );
  }
}

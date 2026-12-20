import 'package:flutter/material.dart';

import 'vd_tokens.dart';

/// Cartão vd: branco arredondado com borda no tema claro,
/// superfície petróleo com borda petróleo claro no escuro.
class VdCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color? color;
  final bool dark;

  const VdCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(VdEspacamentos.g),
    this.color,
    this.dark = false,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: color ?? (dark ? VdCores.superficieEscura : VdCores.superficie),
        borderRadius: VdRaios.cartaoBordas,
        border: Border.all(
          color: dark ? VdCores.petroleoClaro : VdCores.borda,
        ),
        boxShadow: dark
            ? null
            : const <BoxShadow>[
                BoxShadow(
                  color: Color(0x0F10242B),
                  blurRadius: 12,
                  offset: Offset(0, 4),
                ),
              ],
      ),
      child: child,
    );
  }
}

/// Interruptor vd: trilha verde Virtux quando ligado.
/// Com [label], o texto ao lado também alterna o valor.
class VdSwitch extends StatelessWidget {
  final bool value;
  final ValueChanged<bool>? onChanged;
  final String? label;

  const VdSwitch({
    super.key,
    required this.value,
    required this.onChanged,
    this.label,
  });

  @override
  Widget build(BuildContext context) {
    final Widget control = Switch(
      value: value,
      onChanged: onChanged,
      activeThumbColor: Colors.white,
      activeTrackColor: VdCores.lima,
      inactiveThumbColor: Colors.white,
      inactiveTrackColor: VdCores.borda,
      trackOutlineColor: WidgetStateProperty.all<Color>(Colors.transparent),
    );
    if (label == null) {
      return control;
    }
    return InkWell(
      onTap: onChanged == null ? null : () => onChanged!(!value),
      borderRadius: VdRaios.campoBordas,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          control,
          const SizedBox(width: VdEspacamentos.p),
          Flexible(
            child: Text(
              label!,
              style: TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 14,
                fontWeight: FontWeight.w500,
                color: onChanged == null
                    ? VdCores.textoSecundario
                    : VdCores.textoEscuro,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Rádio vd desenhado pelo próprio sistema: anel que ganha
/// ponto verde Virtux quando selecionado.
class VdRadio<T> extends StatelessWidget {
  final T value;
  final T? groupValue;
  final ValueChanged<T?>? onChanged;
  final String? label;

  const VdRadio({
    super.key,
    required this.value,
    required this.groupValue,
    required this.onChanged,
    this.label,
  });

  bool get _selected => value == groupValue;
  bool get _enabled => onChanged != null;

  @override
  Widget build(BuildContext context) {
    final Widget dot = AnimatedContainer(
      duration: VdDuracoes.alternarChave,
      width: 20,
      height: 20,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: Colors.transparent,
        border: Border.all(
          color: _selected
              ? VdCores.lima
              : (_enabled ? VdCores.textoSecundario : VdCores.borda),
          width: 2,
        ),
      ),
      child: Center(
        child: AnimatedContainer(
          duration: VdDuracoes.alternarChave,
          width: _selected ? 10 : 0,
          height: _selected ? 10 : 0,
          decoration: const BoxDecoration(
            shape: BoxShape.circle,
            color: VdCores.lima,
          ),
        ),
      ),
    );
    final Widget body = label == null
        ? dot
        : Row(
            mainAxisSize: MainAxisSize.min,
            children: <Widget>[
              dot,
              const SizedBox(width: VdEspacamentos.p),
              Flexible(
                child: Text(
                  label!,
                  style: TextStyle(
                    fontFamily: VdTipografia.familiaFonte,
                    fontSize: 14,
                    fontWeight: FontWeight.w500,
                    color:
                        _enabled ? VdCores.textoEscuro : VdCores.textoSecundario,
                  ),
                ),
              ),
            ],
          );
    return InkWell(
      onTap: _enabled ? () => onChanged!(value) : null,
      borderRadius: VdRaios.campoBordas,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
        child: body,
      ),
    );
  }
}

/// Trilha de navegação vd: itens separados por chevron,
/// o último é a página atual e não é clicável.
class VdBreadcrumb extends StatelessWidget {
  final List<String> items;
  final ValueChanged<int>? onTap;

  const VdBreadcrumb({super.key, required this.items, this.onTap});

  @override
  Widget build(BuildContext context) {
    final List<Widget> children = <Widget>[];
    for (int i = 0; i < items.length; i++) {
      final bool last = i == items.length - 1;
      if (i > 0) {
        children.add(
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: 4),
            child: Icon(
              Icons.chevron_right,
              size: 16,
              color: VdCores.textoSecundario,
            ),
          ),
        );
      }
      final Widget text = Text(
        items[i],
        style: TextStyle(
          fontFamily: VdTipografia.familiaFonte,
          fontSize: 13,
          fontWeight: last ? FontWeight.w700 : FontWeight.w500,
          color: last ? VdCores.textoEscuro : VdCores.textoSecundario,
        ),
      );
      if (!last && onTap != null) {
        children.add(
          InkWell(
            onTap: () => onTap!(i),
            borderRadius: BorderRadius.circular(6),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 2, vertical: 2),
              child: text,
            ),
          ),
        );
      } else {
        children.add(text);
      }
    }
    return Row(mainAxisSize: MainAxisSize.min, children: children);
  }
}

/// Envolve o filho com a microinteração de pressionar do sistema vd
/// (escala 0,98 enquanto o dedo ou o mouse está em cima).
class _PressScale extends StatefulWidget {
  final Widget child;
  final VoidCallback? onTap;

  const _PressScale({required this.child, required this.onTap});

  @override
  State<_PressScale> createState() => _PressScaleState();
}

class _PressScaleState extends State<_PressScale> {
  bool _down = false;

  void _setDown(bool value) {
    if (mounted && _down != value) {
      setState(() => _down = value);
    }
  }

  @override
  Widget build(BuildContext context) {
    final bool enabled = widget.onTap != null;
    return GestureDetector(
      onTap: widget.onTap,
      onTapDown: enabled ? (_) => _setDown(true) : null,
      onTapUp: enabled ? (_) => _setDown(false) : null,
      onTapCancel: enabled ? () => _setDown(false) : null,
      child: AnimatedScale(
        scale: _down ? VdDuracoes.escalaToque : 1,
        duration: const Duration(milliseconds: 100),
        child: Opacity(opacity: enabled ? 1 : 0.55, child: widget.child),
      ),
    );
  }
}

/// Botão primário vd: fundo verde Virtux, texto petróleo profundo.
class VdBotaoPrimario extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;

  const VdBotaoPrimario({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return _PressScale(
      onTap: onPressed,
      child: Container(
        height: 40,
        padding: const EdgeInsets.symmetric(horizontal: 18),
        decoration: const BoxDecoration(
          color: VdCores.lima,
          borderRadius: VdRaios.campoBordas,
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            if (icon != null) ...<Widget>[
              Icon(icon, size: 18, color: VdCores.petroleoProfundo),
              const SizedBox(width: VdEspacamentos.p),
            ],
            Text(
              label,
              style: const TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 14,
                fontWeight: FontWeight.w700,
                color: VdCores.petroleoProfundo,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Botão secundário vd: contorno, sem fundo.
class VdBotaoSecundario extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool dark;

  const VdBotaoSecundario({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon,
    this.dark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color foreground = dark ? VdCores.textoSobreEscuro : VdCores.textoEscuro;
    final Color border = dark ? VdCores.petroleoClaro : VdCores.borda;
    return _PressScale(
      onTap: onPressed,
      child: Container(
        height: 40,
        padding: const EdgeInsets.symmetric(horizontal: 18),
        decoration: BoxDecoration(
          color: Colors.transparent,
          borderRadius: VdRaios.campoBordas,
          border: Border.all(color: border),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            if (icon != null) ...<Widget>[
              Icon(icon, size: 18, color: foreground),
              const SizedBox(width: VdEspacamentos.p),
            ],
            Text(
              label,
              style: TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 14,
                fontWeight: FontWeight.w700,
                color: foreground,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

import 'package:flutter/material.dart';

/// Sistema visual vd do Virtux Desk.
///
/// Cores, raios, espaçamentos, durações e tipografia definidos na
/// especificação da interface (ESPEC-RECRIACAO-05). Tudo que é tela
/// usa estes tokens, nunca valores soltos.

/// Paleta vd.
class VdColors {
  VdColors._();

  /// Petróleo da marca: sidebar, cartão Nova conexão, identidade.
  static const Color petrol = Color(0xFF012933);

  /// Petróleo profundo: gradientes e texto sobre o verde.
  static const Color petrolDeep = Color(0xFF01222A);

  /// Petróleo claro: item selecionado e bordas no escuro.
  static const Color petrolLight = Color(0xFF0A3D4D);

  /// Verde Virtux: ação primária, switches, rádios, foco, estado ativo.
  static const Color lime = Color(0xFFABDF2E);

  /// Fundo claro das telas.
  static const Color contentBg = Color(0xFFF5F4F0);

  /// Superfície dos cards no claro.
  static const Color surface = Color(0xFFFFFFFF);

  /// Texto principal no claro.
  static const Color textDark = Color(0xFF10242B);

  /// Texto secundário.
  static const Color textSecondary = Color(0xFF64748B);

  /// Borda dos cards no claro.
  static const Color border = Color(0xFFD6DBDD);

  /// Superfície escura: moldura da sessão, CM, diálogos no escuro.
  static const Color darkSurface = Color(0xFF082F38);

  /// Texto sobre superfície escura.
  static const Color textOnDark = Color(0xFFF8FAFC);

  /// Erro e ação destrutiva.
  static const Color error = Color(0xFFDC4545);

  /// Avisos, banner de instalação, conexão insegura.
  static const Color warn = Color(0xFFD99B24);

  /// Fundo do banner de instalação.
  static const Color bannerBg = Color(0xFFF3EDE2);

  /// Petróleo vivo herdado: foco e links fora das telas redesenhadas.
  static const Color accent = Color(0xFF016A7E);

  /// Verde escuro de apoio: selo de segurança no claro.
  static const Color idColor = Color(0xFF5E940F);
}

/// Raios de canto do sistema: 16 nos cards, 10 em campos e botões,
/// 18 nos diálogos.
class VdRadius {
  VdRadius._();

  static const double card = 16;
  static const double field = 10;
  static const double dialog = 18;

  static const BorderRadius cardAll =
      BorderRadius.all(Radius.circular(card));
  static const BorderRadius fieldAll =
      BorderRadius.all(Radius.circular(field));
  static const BorderRadius dialogAll =
      BorderRadius.all(Radius.circular(dialog));
}

/// Escala de espaçamento usada em margens e respiros internos.
class VdSpacing {
  VdSpacing._();

  static const double xs = 4;
  static const double sm = 8;
  static const double md = 12;
  static const double lg = 16;
  static const double xl = 24;
  static const double xxl = 32;
}

/// Durações alvo das microinterações vd.
class VdDurations {
  VdDurations._();

  static const Duration hover = Duration(milliseconds: 120);
  static const Duration menuOpen = Duration(milliseconds: 140);
  static const Duration menuClose = Duration(milliseconds: 100);
  static const Duration switchToggle = Duration(milliseconds: 150);
  static const Duration tabChange = Duration(milliseconds: 180);
  static const Duration modal = Duration(milliseconds: 160);

  /// Espera antes de mostrar tooltip nos componentes novos.
  static const Duration tooltipWait = Duration(milliseconds: 350);

  /// Escala ao pressionar um botão.
  static const double pressScale = 0.98;
}

/// Tipografia vd: Manrope em tudo, algarismos tabulares nos IDs.
class VdType {
  VdType._();

  static const String fontFamily = 'Manrope';

  static const List<FontFeature> tabularFigures = <FontFeature>[
    FontFeature.tabularFigures(),
  ];

  /// Estilo dos números de ID, que não podem pular de largura.
  static TextStyle idNumber({required Color color, double fontSize = 15}) {
    return TextStyle(
      fontFamily: fontFamily,
      fontSize: fontSize,
      fontWeight: FontWeight.w700,
      color: color,
      fontFeatures: tabularFigures,
    );
  }

  /// TextTheme vd a partir da cor de texto principal e da secundária.
  static TextTheme textTheme(Color primary, Color secondary) {
    return TextTheme(
      headlineSmall: TextStyle(
        fontFamily: fontFamily,
        fontSize: 22,
        fontWeight: FontWeight.w800,
        color: primary,
        height: 1.2,
      ),
      titleLarge: TextStyle(
        fontFamily: fontFamily,
        fontSize: 18,
        fontWeight: FontWeight.w800,
        color: primary,
        height: 1.25,
      ),
      titleMedium: TextStyle(
        fontFamily: fontFamily,
        fontSize: 16,
        fontWeight: FontWeight.w700,
        color: primary,
        height: 1.3,
      ),
      titleSmall: TextStyle(
        fontFamily: fontFamily,
        fontSize: 14,
        fontWeight: FontWeight.w700,
        color: primary,
        height: 1.3,
      ),
      bodyLarge: TextStyle(
        fontFamily: fontFamily,
        fontSize: 15,
        fontWeight: FontWeight.w500,
        color: primary,
        height: 1.4,
      ),
      bodyMedium: TextStyle(
        fontFamily: fontFamily,
        fontSize: 14,
        fontWeight: FontWeight.w500,
        color: primary,
        height: 1.4,
      ),
      bodySmall: TextStyle(
        fontFamily: fontFamily,
        fontSize: 13,
        fontWeight: FontWeight.w500,
        color: secondary,
        height: 1.4,
      ),
      labelLarge: TextStyle(
        fontFamily: fontFamily,
        fontSize: 14,
        fontWeight: FontWeight.w700,
        color: primary,
      ),
      labelMedium: TextStyle(
        fontFamily: fontFamily,
        fontSize: 12,
        fontWeight: FontWeight.w600,
        color: secondary,
      ),
      labelSmall: TextStyle(
        fontFamily: fontFamily,
        fontSize: 11,
        fontWeight: FontWeight.w600,
        color: secondary,
      ),
    );
  }
}

/// Temas claro e escuro do Virtux Desk montados sobre os tokens vd.
class VdTheme {
  VdTheme._();

  static ThemeData light() {
    final ColorScheme scheme = ColorScheme.fromSeed(
      seedColor: VdColors.petrol,
      brightness: Brightness.light,
    ).copyWith(
      primary: VdColors.petrol,
      onPrimary: VdColors.textOnDark,
      secondary: VdColors.lime,
      onSecondary: VdColors.petrolDeep,
      surface: VdColors.surface,
      onSurface: VdColors.textDark,
      error: VdColors.error,
      outline: VdColors.border,
    );
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      colorScheme: scheme,
      scaffoldBackgroundColor: VdColors.contentBg,
      canvasColor: VdColors.contentBg,
      fontFamily: VdType.fontFamily,
      textTheme: VdType.textTheme(VdColors.textDark, VdColors.textSecondary),
      dividerColor: VdColors.border,
      hoverColor: VdColors.petrol.withValues(alpha: 0.05),
      focusColor: VdColors.lime.withValues(alpha: 0.35),
      cardTheme: const CardThemeData(
        color: VdColors.surface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: VdRadius.cardAll,
          side: BorderSide(color: VdColors.border),
        ),
      ),
      dialogTheme: const DialogThemeData(
        backgroundColor: VdColors.surface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: VdRadius.dialogAll,
          side: BorderSide(color: VdColors.border),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: VdColors.surface,
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
        border: const OutlineInputBorder(
          borderRadius: VdRadius.fieldAll,
          borderSide: BorderSide(color: VdColors.border),
        ),
        enabledBorder: const OutlineInputBorder(
          borderRadius: VdRadius.fieldAll,
          borderSide: BorderSide(color: VdColors.border),
        ),
        focusedBorder: const OutlineInputBorder(
          borderRadius: VdRadius.fieldAll,
          borderSide: BorderSide(color: VdColors.lime, width: 1.6),
        ),
        errorBorder: const OutlineInputBorder(
          borderRadius: VdRadius.fieldAll,
          borderSide: BorderSide(color: VdColors.error),
        ),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.disabled)) {
            return VdColors.textSecondary;
          }
          return Colors.white;
        }),
        trackColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdColors.lime;
          }
          return VdColors.border;
        }),
        trackOutlineColor:
            WidgetStateProperty.all<Color>(Colors.transparent),
      ),
      radioTheme: RadioThemeData(
        fillColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdColors.lime;
          }
          return VdColors.textSecondary;
        }),
      ),
      checkboxTheme: CheckboxThemeData(
        fillColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdColors.lime;
          }
          return Colors.transparent;
        }),
        checkColor: WidgetStateProperty.all<Color>(VdColors.petrolDeep),
        side: const BorderSide(color: VdColors.border, width: 1.6),
      ),
      tooltipTheme: const TooltipThemeData(
        waitDuration: VdDurations.tooltipWait,
      ),
    );
  }

  static ThemeData dark() {
    final ColorScheme scheme = ColorScheme.fromSeed(
      seedColor: VdColors.petrol,
      brightness: Brightness.dark,
    ).copyWith(
      primary: VdColors.lime,
      onPrimary: VdColors.petrolDeep,
      secondary: VdColors.lime,
      onSecondary: VdColors.petrolDeep,
      surface: VdColors.darkSurface,
      onSurface: VdColors.textOnDark,
      error: VdColors.error,
      outline: VdColors.petrolLight,
    );
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      colorScheme: scheme,
      scaffoldBackgroundColor: VdColors.petrolDeep,
      canvasColor: VdColors.petrolDeep,
      fontFamily: VdType.fontFamily,
      textTheme: VdType.textTheme(
        VdColors.textOnDark,
        VdColors.textOnDark.withValues(alpha: 0.65),
      ),
      dividerColor: VdColors.petrolLight,
      hoverColor: VdColors.petrolLight.withValues(alpha: 0.5),
      focusColor: VdColors.lime.withValues(alpha: 0.35),
      cardTheme: const CardThemeData(
        color: VdColors.darkSurface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: VdRadius.cardAll,
          side: BorderSide(color: VdColors.petrolLight),
        ),
      ),
      dialogTheme: const DialogThemeData(
        backgroundColor: VdColors.darkSurface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: VdRadius.dialogAll,
          side: BorderSide(color: VdColors.petrolLight),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: VdColors.darkSurface,
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
        border: const OutlineInputBorder(
          borderRadius: VdRadius.fieldAll,
          borderSide: BorderSide(color: VdColors.petrolLight),
        ),
        enabledBorder: const OutlineInputBorder(
          borderRadius: VdRadius.fieldAll,
          borderSide: BorderSide(color: VdColors.petrolLight),
        ),
        focusedBorder: const OutlineInputBorder(
          borderRadius: VdRadius.fieldAll,
          borderSide: BorderSide(color: VdColors.lime, width: 1.6),
        ),
        errorBorder: const OutlineInputBorder(
          borderRadius: VdRadius.fieldAll,
          borderSide: BorderSide(color: VdColors.error),
        ),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.disabled)) {
            return VdColors.textSecondary;
          }
          return Colors.white;
        }),
        trackColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdColors.lime;
          }
          return VdColors.petrolLight;
        }),
        trackOutlineColor:
            WidgetStateProperty.all<Color>(Colors.transparent),
      ),
      radioTheme: RadioThemeData(
        fillColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdColors.lime;
          }
          return VdColors.textOnDark;
        }),
      ),
      checkboxTheme: CheckboxThemeData(
        fillColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdColors.lime;
          }
          return Colors.transparent;
        }),
        checkColor: WidgetStateProperty.all<Color>(VdColors.petrolDeep),
        side: const BorderSide(color: VdColors.petrolLight, width: 1.6),
      ),
      tooltipTheme: const TooltipThemeData(
        waitDuration: VdDurations.tooltipWait,
      ),
    );
  }
}

import 'package:flutter/material.dart';

/// Sistema visual vd do Virtux Desk.
///
/// Cores, raios, espaçamentos, durações e tipografia definidos na
/// especificação da interface (ESPEC-RECRIACAO-05). Tudo que é tela
/// usa estes tokens, nunca valores soltos.

/// Paleta vd.
class VdCores {
  VdCores._();

  /// Petróleo da marca: sidebar, cartão Nova conexão, identidade.
  static const Color petroleo = Color(0xFF012933);

  /// Petróleo profundo: gradientes e texto sobre o verde.
  static const Color petroleoProfundo = Color(0xFF01222A);

  /// Petróleo claro: item selecionado e bordas no escuro.
  static const Color petroleoClaro = Color(0xFF0A3D4D);

  /// Verde Virtux: ação primária, switches, rádios, foco, estado ativo.
  static const Color lima = Color(0xFFABDF2E);

  /// Fundo claro das telas.
  static const Color fundoConteudo = Color(0xFFF5F4F0);

  /// Superfície dos cards no claro.
  static const Color superficie = Color(0xFFFFFFFF);

  /// Texto principal no claro.
  static const Color textoEscuro = Color(0xFF10242B);

  /// Texto secundário.
  static const Color textoSecundario = Color(0xFF64748B);

  /// Borda dos cards no claro.
  static const Color borda = Color(0xFFD6DBDD);

  /// Superfície escura: moldura da sessão, CM, diálogos no escuro.
  static const Color superficieEscura = Color(0xFF082F38);

  /// Texto sobre superfície escura.
  static const Color textoSobreEscuro = Color(0xFFF8FAFC);

  /// Erro e ação destrutiva.
  static const Color erro = Color(0xFFDC4545);

  /// Avisos, banner de instalação, conexão insegura.
  static const Color aviso = Color(0xFFD99B24);

  /// Fundo do banner de instalação.
  static const Color fundoBanner = Color(0xFFF3EDE2);

  /// Petróleo vivo herdado: foco e links fora das telas redesenhadas.
  static const Color destaque = Color(0xFF016A7E);

  /// Verde escuro de apoio: selo de segurança no claro.
  static const Color corId = Color(0xFF5E940F);
}

/// Raios de canto do sistema: 16 nos cards, 10 em campos e botões,
/// 18 nos diálogos.
class VdRaios {
  VdRaios._();

  static const double cartao = 16;
  static const double campo = 10;
  static const double dialogo = 18;

  static const BorderRadius cartaoBordas =
      BorderRadius.all(Radius.circular(cartao));
  static const BorderRadius campoBordas =
      BorderRadius.all(Radius.circular(campo));
  static const BorderRadius dialogoBordas =
      BorderRadius.all(Radius.circular(dialogo));
}

/// Escala de espaçamento usada em margens e respiros internos.
class VdEspacamentos {
  VdEspacamentos._();

  static const double pp = 4;
  static const double p = 8;
  static const double m = 12;
  static const double g = 16;
  static const double gg = 24;
  static const double ggg = 32;
}

/// Durações alvo das microinterações vd.
class VdDuracoes {
  VdDuracoes._();

  static const Duration aoPassarMouse = Duration(milliseconds: 120);
  static const Duration abrirMenu = Duration(milliseconds: 140);
  static const Duration fecharMenu = Duration(milliseconds: 100);
  static const Duration alternarChave = Duration(milliseconds: 150);
  static const Duration trocaAba = Duration(milliseconds: 180);
  static const Duration modal = Duration(milliseconds: 160);

  /// Espera antes de mostrar tooltip nos componentes novos.
  static const Duration esperaDica = Duration(milliseconds: 350);

  /// Escala ao pressionar um botão.
  static const double escalaToque = 0.98;
}

/// Tipografia vd: Manrope em tudo, algarismos tabulares nos IDs.
class VdTipografia {
  VdTipografia._();

  static const String familiaFonte = 'Manrope';

  static const List<FontFeature> algarismosTabulares = <FontFeature>[
    FontFeature.tabularFigures(),
  ];

  /// Estilo dos números de ID, que não podem pular de largura.
  static TextStyle numeroId({required Color color, double fontSize = 15}) {
    return TextStyle(
      fontFamily: familiaFonte,
      fontSize: fontSize,
      fontWeight: FontWeight.w700,
      color: color,
      fontFeatures: algarismosTabulares,
    );
  }

  /// TextTheme vd a partir da cor de texto principal e da secundária.
  static TextTheme temaTexto(Color principal, Color secundaria) {
    return TextTheme(
      headlineSmall: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 22,
        fontWeight: FontWeight.w800,
        color: principal,
        height: 1.2,
      ),
      titleLarge: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 18,
        fontWeight: FontWeight.w800,
        color: principal,
        height: 1.25,
      ),
      titleMedium: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 16,
        fontWeight: FontWeight.w700,
        color: principal,
        height: 1.3,
      ),
      titleSmall: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 14,
        fontWeight: FontWeight.w700,
        color: principal,
        height: 1.3,
      ),
      bodyLarge: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 15,
        fontWeight: FontWeight.w500,
        color: principal,
        height: 1.4,
      ),
      bodyMedium: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 14,
        fontWeight: FontWeight.w500,
        color: principal,
        height: 1.4,
      ),
      bodySmall: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 13,
        fontWeight: FontWeight.w500,
        color: secundaria,
        height: 1.4,
      ),
      labelLarge: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 14,
        fontWeight: FontWeight.w700,
        color: principal,
      ),
      labelMedium: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 12,
        fontWeight: FontWeight.w600,
        color: secundaria,
      ),
      labelSmall: TextStyle(
        fontFamily: familiaFonte,
        fontSize: 11,
        fontWeight: FontWeight.w600,
        color: secundaria,
      ),
    );
  }
}

/// Temas claro e escuro do Virtux Desk montados sobre os tokens vd.
class VdTema {
  VdTema._();

  static ThemeData claro() {
    final ColorScheme scheme = ColorScheme.fromSeed(
      seedColor: VdCores.petroleo,
      brightness: Brightness.light,
    ).copyWith(
      primary: VdCores.petroleo,
      onPrimary: VdCores.textoSobreEscuro,
      secondary: VdCores.lima,
      onSecondary: VdCores.petroleoProfundo,
      surface: VdCores.superficie,
      onSurface: VdCores.textoEscuro,
      error: VdCores.erro,
      outline: VdCores.borda,
    );
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      colorScheme: scheme,
      scaffoldBackgroundColor: VdCores.fundoConteudo,
      canvasColor: VdCores.fundoConteudo,
      fontFamily: VdTipografia.familiaFonte,
      textTheme: VdTipografia.temaTexto(VdCores.textoEscuro, VdCores.textoSecundario),
      dividerColor: VdCores.borda,
      hoverColor: VdCores.petroleo.withValues(alpha: 0.05),
      focusColor: VdCores.lima.withValues(alpha: 0.35),
      cardTheme: const CardThemeData(
        color: VdCores.superficie,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: VdRaios.cartaoBordas,
          side: BorderSide(color: VdCores.borda),
        ),
      ),
      dialogTheme: const DialogThemeData(
        backgroundColor: VdCores.superficie,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: VdRaios.dialogoBordas,
          side: BorderSide(color: VdCores.borda),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: VdCores.superficie,
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
        border: const OutlineInputBorder(
          borderRadius: VdRaios.campoBordas,
          borderSide: BorderSide(color: VdCores.borda),
        ),
        enabledBorder: const OutlineInputBorder(
          borderRadius: VdRaios.campoBordas,
          borderSide: BorderSide(color: VdCores.borda),
        ),
        focusedBorder: const OutlineInputBorder(
          borderRadius: VdRaios.campoBordas,
          borderSide: BorderSide(color: VdCores.lima, width: 1.6),
        ),
        errorBorder: const OutlineInputBorder(
          borderRadius: VdRaios.campoBordas,
          borderSide: BorderSide(color: VdCores.erro),
        ),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.disabled)) {
            return VdCores.textoSecundario;
          }
          return Colors.white;
        }),
        trackColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdCores.lima;
          }
          return VdCores.borda;
        }),
        trackOutlineColor:
            WidgetStateProperty.all<Color>(Colors.transparent),
      ),
      radioTheme: RadioThemeData(
        fillColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdCores.lima;
          }
          return VdCores.textoSecundario;
        }),
      ),
      checkboxTheme: CheckboxThemeData(
        fillColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdCores.lima;
          }
          return Colors.transparent;
        }),
        checkColor: WidgetStateProperty.all<Color>(VdCores.petroleoProfundo),
        side: const BorderSide(color: VdCores.borda, width: 1.6),
      ),
      tooltipTheme: const TooltipThemeData(
        waitDuration: VdDuracoes.esperaDica,
      ),
    );
  }

  static ThemeData escuro() {
    final ColorScheme scheme = ColorScheme.fromSeed(
      seedColor: VdCores.petroleo,
      brightness: Brightness.dark,
    ).copyWith(
      primary: VdCores.lima,
      onPrimary: VdCores.petroleoProfundo,
      secondary: VdCores.lima,
      onSecondary: VdCores.petroleoProfundo,
      surface: VdCores.superficieEscura,
      onSurface: VdCores.textoSobreEscuro,
      error: VdCores.erro,
      outline: VdCores.petroleoClaro,
    );
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      colorScheme: scheme,
      scaffoldBackgroundColor: VdCores.petroleoProfundo,
      canvasColor: VdCores.petroleoProfundo,
      fontFamily: VdTipografia.familiaFonte,
      textTheme: VdTipografia.temaTexto(
        VdCores.textoSobreEscuro,
        VdCores.textoSobreEscuro.withValues(alpha: 0.65),
      ),
      dividerColor: VdCores.petroleoClaro,
      hoverColor: VdCores.petroleoClaro.withValues(alpha: 0.5),
      focusColor: VdCores.lima.withValues(alpha: 0.35),
      cardTheme: const CardThemeData(
        color: VdCores.superficieEscura,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: VdRaios.cartaoBordas,
          side: BorderSide(color: VdCores.petroleoClaro),
        ),
      ),
      dialogTheme: const DialogThemeData(
        backgroundColor: VdCores.superficieEscura,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: VdRaios.dialogoBordas,
          side: BorderSide(color: VdCores.petroleoClaro),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: VdCores.superficieEscura,
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
        border: const OutlineInputBorder(
          borderRadius: VdRaios.campoBordas,
          borderSide: BorderSide(color: VdCores.petroleoClaro),
        ),
        enabledBorder: const OutlineInputBorder(
          borderRadius: VdRaios.campoBordas,
          borderSide: BorderSide(color: VdCores.petroleoClaro),
        ),
        focusedBorder: const OutlineInputBorder(
          borderRadius: VdRaios.campoBordas,
          borderSide: BorderSide(color: VdCores.lima, width: 1.6),
        ),
        errorBorder: const OutlineInputBorder(
          borderRadius: VdRaios.campoBordas,
          borderSide: BorderSide(color: VdCores.erro),
        ),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.disabled)) {
            return VdCores.textoSecundario;
          }
          return Colors.white;
        }),
        trackColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdCores.lima;
          }
          return VdCores.petroleoClaro;
        }),
        trackOutlineColor:
            WidgetStateProperty.all<Color>(Colors.transparent),
      ),
      radioTheme: RadioThemeData(
        fillColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdCores.lima;
          }
          return VdCores.textoSobreEscuro;
        }),
      ),
      checkboxTheme: CheckboxThemeData(
        fillColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return VdCores.lima;
          }
          return Colors.transparent;
        }),
        checkColor: WidgetStateProperty.all<Color>(VdCores.petroleoProfundo),
        side: const BorderSide(color: VdCores.petroleoClaro, width: 1.6),
      ),
      tooltipTheme: const TooltipThemeData(
        waitDuration: VdDuracoes.esperaDica,
      ),
    );
  }
}

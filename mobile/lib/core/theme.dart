import 'package:material_ui/material_ui.dart';

/// Colours of the app: deep emerald and gold as in frontend-web, and one colour for each kind of place.
class ShfTheme {
  static const Color emerald = Color(0xFF0F766E);
  static const Color emeraldDeep = Color(0xFF064E47);
  static const Color emeraldBright = Color(0xFF34D399);
  static const Color gold = Color(0xFFE0A526);

  static const LinearGradient hero = LinearGradient(
    colors: [Color(0xFF064E47), Color(0xFF0F766E), Color(0xFF14937F)],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static ThemeData light() => _build(
        const ColorScheme.light(
          primary: emerald,
          onPrimary: Colors.white,
          primaryContainer: Color(0xFFD5F2EA),
          onPrimaryContainer: Color(0xFF064E47),
          secondary: gold,
          onSecondary: Color(0xFF1E293B),
          secondaryContainer: Color(0xFFD5F2EA),
          onSecondaryContainer: Color(0xFF064E47),
          surface: Colors.white,
          onSurface: Color(0xFF10231F),
          onSurfaceVariant: Color(0xFF536661),
          error: Color(0xFFC62828),
          onError: Colors.white,
          outline: Color(0xFFC3D0CC),
          outlineVariant: Color(0xFFE3EBE8),
          surfaceContainerHighest: Color(0xFFEDF3F1),
        ),
        const Color(0xFFF3F7F5),
      );

  static ThemeData dark() => _build(
        const ColorScheme.dark(
          primary: emeraldBright,
          onPrimary: Color(0xFF05291F),
          primaryContainer: Color(0xFF0C4A40),
          onPrimaryContainer: Color(0xFFB7F5DF),
          secondary: Color(0xFFF2C14E),
          onSecondary: Color(0xFF1E293B),
          secondaryContainer: Color(0xFF0C4A40),
          onSecondaryContainer: Color(0xFFB7F5DF),
          surface: Color(0xFF14211F),
          onSurface: Color(0xFFEAF3F0),
          onSurfaceVariant: Color(0xFF9DB1AB),
          error: Color(0xFFFF8A80),
          onError: Color(0xFF3B0A0A),
          outline: Color(0xFF3A4D48),
          outlineVariant: Color(0xFF22332F),
          surfaceContainerHighest: Color(0xFF1D2D2A),
        ),
        const Color(0xFF0B1513),
      );

  static ThemeData _build(ColorScheme cs, Color background) {
    final shape = RoundedRectangleBorder(borderRadius: BorderRadius.circular(16));
    const label = TextStyle(fontFamily: 'Geist', fontFamilyFallback: ['NotoSansKhmer'], fontSize: 15, fontWeight: FontWeight.w600);
    OutlineInputBorder border(Color color, [double width = 1]) =>
        OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide(color: color, width: width));
    return ThemeData(
      useMaterial3: true,
      colorScheme: cs,
      fontFamily: 'Geist',
      fontFamilyFallback: const ['NotoSansKhmer'],
      scaffoldBackgroundColor: background,
      splashFactory: InkSparkle.splashFactory,
      appBarTheme: AppBarTheme(
        backgroundColor: background,
        foregroundColor: cs.onSurface,
        elevation: 0,
        scrolledUnderElevation: 0,
        surfaceTintColor: Colors.transparent,
        centerTitle: false,
        titleTextStyle: label.copyWith(fontSize: 24, fontWeight: FontWeight.w700, color: cs.onSurface),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: cs.surfaceContainerHighest,
        border: border(Colors.transparent),
        enabledBorder: border(Colors.transparent),
        focusedBorder: border(cs.primary, 2),
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
      ),
      filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(minimumSize: const Size(48, 48), shape: shape, textStyle: label)),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(minimumSize: const Size(48, 48), shape: shape, textStyle: label, side: BorderSide(color: cs.outline)),
      ),
      textButtonTheme: TextButtonThemeData(style: TextButton.styleFrom(minimumSize: const Size(48, 48), shape: shape, textStyle: label)),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: cs.surface,
        surfaceTintColor: Colors.transparent,
        indicatorColor: cs.primaryContainer,
        height: 72,
        labelTextStyle: WidgetStateProperty.resolveWith((states) {
          final on = states.contains(WidgetState.selected);
          return label.copyWith(fontSize: 12, fontWeight: on ? FontWeight.w700 : FontWeight.w500, color: on ? cs.primary : cs.onSurfaceVariant);
        }),
        iconTheme: WidgetStateProperty.resolveWith(
          (states) => IconThemeData(size: 24, color: states.contains(WidgetState.selected) ? cs.onPrimaryContainer : cs.onSurfaceVariant),
        ),
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: cs.surface,
        surfaceTintColor: Colors.transparent,
        showDragHandle: true,
        shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(28))),
      ),
      dialogTheme: DialogThemeData(backgroundColor: cs.surface, surfaceTintColor: Colors.transparent, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(28))),
      snackBarTheme: SnackBarThemeData(behavior: SnackBarBehavior.floating, shape: shape),
      dividerTheme: DividerThemeData(color: cs.outlineVariant, space: 1),
    );
  }
}

/// The kinds of places, each with its own icon and colour, so that people find them without reading.
enum Place {
  house('house', 'House', Icons.home_rounded, '/house', Color(0xFFB45309), Color(0xFFFBBF24)),
  poultry('poultry', 'Poultry', Icons.egg_rounded, '/poultry', Color(0xFFC2410C), Color(0xFFFB923C)),
  hydroponic('hydroponic', 'Hydroponics', Icons.eco_rounded, '/hydroponics', Color(0xFF047857), Color(0xFF34D399)),
  irrigation('irrigation', 'Irrigation', Icons.water_drop_rounded, '/irrigation', Color(0xFF0369A1), Color(0xFF38BDF8));

  const Place(this.type, this.label, this.icon, this.route, this._light, this._dark);

  final String type;
  final String label;
  final IconData icon;
  final String route;
  final Color _light;
  final Color _dark;

  Color color(BuildContext context) => Theme.of(context).brightness == Brightness.dark ? _dark : _light;

  static Place? of(Object? type) {
    for (final p in values) {
      if (p.type == type) return p;
    }
    return null;
  }
}

/// Meaning colours, readable in both themes.
enum Tone { good, warn, bad, info, neutral }

extension ToneColor on Tone {
  Color color(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    return switch (this) {
      Tone.good => dark ? const Color(0xFF6EE7B7) : const Color(0xFF047857),
      Tone.warn => dark ? const Color(0xFFFCD34D) : const Color(0xFF92400E),
      Tone.bad => dark ? const Color(0xFFFCA5A5) : const Color(0xFFB91C1C),
      Tone.info => dark ? const Color(0xFF7DD3FC) : const Color(0xFF0369A1),
      Tone.neutral => Theme.of(context).colorScheme.onSurfaceVariant,
    };
  }
}

import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'core/app_state.dart';
import 'core/format.dart';
import 'core/theme.dart';
import 'screens/alerts_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/farm_screen.dart';
import 'screens/login_screen.dart';
import 'screens/more_screen.dart';
import 'widgets/ui_kit.dart';

void main() {
  runApp(const ShfMobileApp());
}

class ShfMobileApp extends StatefulWidget {
  const ShfMobileApp({super.key});

  @override
  State<ShfMobileApp> createState() => _ShfMobileAppState();
}

class _ShfMobileAppState extends State<ShfMobileApp> {
  final AppState _state = AppState();

  @override
  void initState() {
    super.initState();
    _state.init();
  }

  @override
  void dispose() {
    _state.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AppScope(
        state: _state,
        child: AnimatedBuilder(
          animation: _state,
          builder: (context, _) {
            final (stage, home) = !_state.initialized
                ? ('start', const SplashScreen())
                : !_state.isAuthenticated
                    ? ('login', const LoginScreen())
                    : _state.mustChangePassword
                        ? ('password', const ForcePasswordChangeScreen())
                        : ('app', const AppShell());
            return MaterialApp(
              key: ValueKey(stage), // a new stage also closes the pages and sheets that were open
              title: 'Smart Home and Farm',
              debugShowCheckedModeBanner: false,
              theme: ShfTheme.light(),
              darkTheme: ShfTheme.dark(),
              themeMode: _state.themeMode,
              home: home,
            );
          },
        ),
      );
}

/// Four places at the bottom, in reach of the thumb. Everything else opens as a page with a back button.
class AppShell extends StatefulWidget {
  const AppShell({super.key});

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _tab = 0;
  Place? _place;
  int _alerts = 0;
  StreamSubscription<Json>? _sub;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_sub == null) {
      _sub = AppScope.read(context).events.listen((e) {
        if ('${e['event']}'.startsWith('alert.')) _count();
      });
      _count();
    }
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  Future<void> _count() async {
    try {
      final page = await AppScope.read(context).api.request('/alerts?status=active&page_size=1');
      if (mounted) setState(() => _alerts = (asMap(page)['total'] as num?)?.toInt() ?? 0);
    } catch (_) {} // the number stays as it was
  }

  void _go(int tab, [Place? place]) => setState(() {
        _tab = tab;
        _place = place ?? _place;
      });

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final titles = [app.tr('Smart Home and Farm'), app.tr('My farm'), app.tr('Alerts'), app.tr('More')];
    Widget bell(IconData icon) => Badge(isLabelVisible: _alerts > 0, label: Text(_alerts > 99 ? '99+' : '$_alerts'), child: Icon(icon));
    return PopScope(
      canPop: _tab == 0,
      onPopInvokedWithResult: (popped, _) {
        if (!popped) _go(0);
      },
      child: Scaffold(
        appBar: AppBar(
          titleSpacing: 20,
          title: _tab == 0
              ? Row(
                  children: [
                    const Logo(size: 34),
                    const SizedBox(width: 10),
                    Expanded(child: Text(titles[0], maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 17))),
                  ],
                )
              : Text(titles[_tab]),
          actions: [
            StatusBadge(app.wsConnected ? app.tr('Live') : app.tr('Reconnecting'), tone: app.wsConnected ? Tone.good : Tone.warn, icon: app.wsConnected ? Icons.bolt_rounded : Icons.sync_rounded),
            const SizedBox(width: 16),
          ],
        ),
        body: switch (_tab) {
          1 => FarmScreen(place: _place, onPlace: (p) => _go(1, p)),
          2 => const AlertsScreen(),
          3 => const MoreScreen(),
          _ => DashboardScreen(onAlerts: () => _go(2), onPlace: (p) => _go(1, p)),
        },
        bottomNavigationBar: NavigationBar(
          selectedIndex: _tab,
          onDestinationSelected: _go,
          destinations: [
            NavigationDestination(icon: const Icon(Icons.home_outlined), selectedIcon: const Icon(Icons.home_rounded), label: app.tr('Home')),
            NavigationDestination(icon: const Icon(Icons.eco_outlined), selectedIcon: const Icon(Icons.eco_rounded), label: app.tr('My farm')),
            NavigationDestination(icon: bell(Icons.notifications_outlined), selectedIcon: bell(Icons.notifications_rounded), label: app.tr('Alerts')),
            NavigationDestination(icon: const Icon(Icons.grid_view_outlined), selectedIcon: const Icon(Icons.grid_view_rounded), label: app.tr('More')),
          ],
        ),
      ),
    );
  }
}

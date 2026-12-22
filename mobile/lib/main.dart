import 'package:material_ui/material_ui.dart';

import 'core/app_state.dart';
import 'core/theme.dart';
import 'screens/admin_screens.dart';
import 'screens/alerts_screen.dart';
import 'screens/cameras_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/house_screen.dart';
import 'screens/hydroponics_screen.dart';
import 'screens/irrigation_screen.dart';
import 'screens/login_screen.dart';
import 'screens/poultry_screen.dart';
import 'screens/profile_screen.dart';
import 'screens/schedules_screen.dart';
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
  Widget build(BuildContext context) {
    return AppScope(
      state: _state,
      child: AnimatedBuilder(
        animation: _state,
        builder: (context, _) {
          return MaterialApp(
            title: 'Smart Home and Farm',
            debugShowCheckedModeBanner: false,
            theme: ShfTheme.light(),
            darkTheme: ShfTheme.dark(),
            themeMode: _state.themeMode,
            home: !_state.initialized
                ? const Scaffold(body: Center(child: CircularProgressIndicator()))
                : !_state.isAuthenticated
                    ? const LoginScreen()
                    : _state.mustChangePassword
                        ? const ForcePasswordChangeScreen()
                        : const AppShell(),
          );
        },
      ),
    );
  }
}

class AppShell extends StatefulWidget {
  const AppShell({super.key});

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  String _route = '/';

  void _go(String route) {
    setState(() => _route = route);
  }

  String _title(AppState app) => switch (_route) {
        '/' => app.tr('Dashboard'),
        '/house' => app.tr('House'),
        '/poultry' => app.tr('Poultry'),
        '/hydroponics' => app.tr('Hydroponics'),
        '/irrigation' => app.tr('Irrigation'),
        '/cameras' => app.tr('Cameras'),
        '/schedules' => app.tr('Schedules'),
        '/alerts' => app.tr('Alerts'),
        '/profile' => app.tr('My profile'),
        '/admin' => app.tr('Overview'),
        '/admin/devices' => app.tr('Devices'),
        '/admin/zones' => app.tr('Zones'),
        '/admin/cameras' => app.tr('Cameras'),
        '/admin/alert-rules' => app.tr('Alert rules'),
        '/admin/users' => app.tr('Users'),
        '/admin/audit-log' => app.tr('Audit log'),
        '/admin/system' => app.tr('System health'),
        _ => app.tr('Dashboard'),
      };

  Widget _body() => switch (_route) {
        '/' => DashboardScreen(onNavigate: _go),
        '/house' => const HouseScreen(),
        '/poultry' => const PoultryScreen(),
        '/hydroponics' => const HydroponicsScreen(),
        '/irrigation' => const IrrigationScreen(),
        '/cameras' => const CamerasScreen(),
        '/schedules' => const SchedulesScreen(),
        '/alerts' => const AlertsScreen(),
        '/profile' => const ProfileScreen(),
        '/admin' => AdminOverviewScreen(onNavigate: _go),
        '/admin/devices' => const AdminDevicesScreen(),
        '/admin/zones' => const AdminZonesScreen(),
        '/admin/cameras' => const AdminCamerasScreen(),
        '/admin/alert-rules' => const AdminAlertRulesScreen(),
        '/admin/users' => const AdminUsersScreen(),
        '/admin/audit-log' => const AdminAuditLogScreen(),
        '/admin/system' => const AdminSystemHealthScreen(),
        _ => DashboardScreen(onNavigate: _go),
      };

  Widget _navItem(BuildContext context, IconData icon, String label, String route) {
    final selected = _route == route;
    return ListTile(
      leading: Icon(icon),
      title: Text(label),
      selected: selected,
      onTap: () {
        Navigator.pop(context);
        _go(route);
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final isAdmin = app.can('admin');
    final bottomIndex = switch (_route) {
      '/' => 0,
      '/hydroponics' => 1,
      '/alerts' => 2,
      '/profile' => 3,
      _ => 0,
    };

    return Scaffold(
      appBar: AppBar(
        title: Text(_title(app)),
        actions: [
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 12),
            child: StatusBadge(
              label: app.wsConnected ? app.tr('Live') : app.tr('Reconnecting'),
              tone: app.wsConnected ? BadgeTone.emerald : BadgeTone.amber,
            ),
          ),
          IconButton(
            tooltip: 'EN / KM',
            icon: Text(app.lang.toUpperCase(), style: const TextStyle(fontWeight: FontWeight.w700)),
            onPressed: () => app.setLanguage(app.lang == 'en' ? 'km' : 'en'),
          ),
          IconButton(
            icon: Icon(app.themeMode == ThemeMode.dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
            onPressed: app.toggleTheme,
          ),
        ],
      ),
      drawer: Drawer(
        child: SafeArea(
          child: ListView(
            padding: EdgeInsets.zero,
            children: [
              DrawerHeader(
                decoration: BoxDecoration(color: Theme.of(context).colorScheme.primary),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisAlignment: MainAxisAlignment.end,
                  children: [
                    const Icon(Icons.eco_rounded, color: Colors.white, size: 32),
                    const SizedBox(height: 8),
                    Text(app.tr('Smart Home and Farm'), style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 16)),
                    Text('${app.user?['display_name'] ?? ''} (${app.user?['role'] ?? ''})', style: const TextStyle(color: Colors.white70, fontSize: 12)),
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
                child: Text(app.tr('Main').toUpperCase(), style: Theme.of(context).textTheme.labelSmall),
              ),
              _navItem(context, Icons.dashboard_outlined, app.tr('Dashboard'), '/'),
              _navItem(context, Icons.home_outlined, app.tr('House'), '/house'),
              _navItem(context, Icons.egg_outlined, app.tr('Poultry'), '/poultry'),
              _navItem(context, Icons.eco_outlined, app.tr('Hydroponics'), '/hydroponics'),
              _navItem(context, Icons.water_drop_outlined, app.tr('Irrigation'), '/irrigation'),
              _navItem(context, Icons.videocam_outlined, app.tr('Cameras'), '/cameras'),
              _navItem(context, Icons.schedule_outlined, app.tr('Schedules'), '/schedules'),
              _navItem(context, Icons.notifications_outlined, app.tr('Alerts'), '/alerts'),
              if (isAdmin) ...[
                const Divider(),
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
                  child: Text(app.tr('Administration').toUpperCase(), style: Theme.of(context).textTheme.labelSmall),
                ),
                _navItem(context, Icons.speed_outlined, app.tr('Overview'), '/admin'),
                _navItem(context, Icons.memory, app.tr('Devices'), '/admin/devices'),
                _navItem(context, Icons.map_outlined, app.tr('Zones'), '/admin/zones'),
                _navItem(context, Icons.camera_outdoor_outlined, app.tr('Cameras'), '/admin/cameras'),
                _navItem(context, Icons.tune, app.tr('Alert rules'), '/admin/alert-rules'),
                _navItem(context, Icons.people_outline, app.tr('Users'), '/admin/users'),
                _navItem(context, Icons.receipt_long_outlined, app.tr('Audit log'), '/admin/audit-log'),
                _navItem(context, Icons.monitor_heart_outlined, app.tr('System health'), '/admin/system'),
              ],
              const Divider(),
              _navItem(context, Icons.person_outline, app.tr('My profile'), '/profile'),
              ListTile(
                leading: const Icon(Icons.logout),
                title: Text(app.tr('Sign out')),
                onTap: () {
                  Navigator.pop(context);
                  app.logout();
                },
              ),
            ],
          ),
        ),
      ),
      body: _body(),
      bottomNavigationBar: NavigationBar(
        selectedIndex: bottomIndex,
        onDestinationSelected: (idx) => _go(['/', '/hydroponics', '/alerts', '/profile'][idx]),
        destinations: [
          NavigationDestination(icon: const Icon(Icons.dashboard_outlined), label: app.tr('Dashboard')),
          NavigationDestination(icon: const Icon(Icons.eco_outlined), label: app.tr('Hydroponics')),
          NavigationDestination(icon: const Icon(Icons.notifications_outlined), label: app.tr('Alerts')),
          NavigationDestination(icon: const Icon(Icons.person_outline), label: app.tr('My profile')),
        ],
      ),
    );
  }
}

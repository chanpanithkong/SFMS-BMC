import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';

class DashboardScreen extends StatefulWidget {
  final void Function(String route) onNavigate;

  const DashboardScreen({super.key, required this.onNavigate});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  List<dynamic> _zones = [];
  List<dynamic> _alerts = [];
  int _alertTotal = 0;
  bool _loading = true;
  String? _error;
  StreamSubscription? _sub;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_sub == null) {
      final app = AppScope.of(context);
      _sub = app.events.listen((e) {
        final ev = (e['event'] ?? '').toString();
        if (ev.startsWith('device.') || ev.startsWith('alert.') || ev.startsWith('zone.') || ev == 'reading') {
          _load(silent: true);
        }
      });
      _load();
    }
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  Future<void> _load({bool silent = false}) async {
    final app = AppScope.of(context);
    if (!silent) setState(() { _loading = true; _error = null; });
    try {
      final results = await Future.wait([
        app.api.request('/zones'),
        app.api.request('/alerts?active=true&page_size=5'),
      ]);
      if (!mounted) return;
      final alertsPage = results[1] as Map<String, dynamic>;
      setState(() {
        _zones = results[0] as List<dynamic>;
        _alerts = (alertsPage['items'] as List<dynamic>? ?? []);
        _alertTotal = (alertsPage['total'] as num?)?.toInt() ?? _alerts.length;
        _loading = false;
        _error = null;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() { _error = e.toString(); _loading = false; });
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(_error!, textAlign: TextAlign.center),
              const SizedBox(height: 12),
              FilledButton(onPressed: _load, child: Text(app.tr('Refresh'))),
            ],
          ),
        ),
      );
    }

    int totalNodes = 0;
    int onlineNodes = 0;
    for (final z in _zones) {
      final nodes = (z['nodes'] as List<dynamic>? ?? []);
      totalNodes += nodes.length;
      onlineNodes += nodes.where((n) => n['online'] == true).length;
    }

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          GridView.count(
            crossAxisCount: MediaQuery.of(context).size.width > 640 ? 3 : 2,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            crossAxisSpacing: 10,
            mainAxisSpacing: 10,
            childAspectRatio: 1.55,
            children: [
              StatCard(
                label: app.tr('Devices online'),
                value: '$onlineNodes / $totalNodes',
                icon: Icons.memory,
                accent: onlineNodes < totalNodes ? ShfTheme.danger : ShfTheme.emerald,
              ),
              StatCard(
                label: app.tr('Active alerts'),
                value: '$_alertTotal',
                icon: Icons.notifications_active_outlined,
                accent: _alertTotal > 0 ? ShfTheme.danger : ShfTheme.emerald,
              ),
              StatCard(
                label: app.tr('Zones'),
                value: '${_zones.length}',
                icon: Icons.grid_view_rounded,
                accent: ShfTheme.info,
              ),
            ],
          ),
          const SizedBox(height: 16),
          SectionCard(
            title: app.tr('Zones'),
            child: _zones.isEmpty
                ? Text(app.tr('No data yet.'))
                : Column(
                    children: _zones.map((z) {
                      final zone = z as Map<String, dynamic>;
                      final type = (zone['type'] ?? '').toString();
                      final nodes = (zone['nodes'] as List<dynamic>? ?? []);
                      final online = nodes.isNotEmpty && nodes.every((n) => n['online'] == true);
                      final route = switch (type) {
                        'house' => '/house',
                        'poultry' => '/poultry',
                        'hydroponic' => '/hydroponics',
                        'irrigation' => '/irrigation',
                        _ => '/',
                      };
                      final icon = switch (type) {
                        'house' => Icons.home_outlined,
                        'poultry' => Icons.egg_outlined,
                        'hydroponic' => Icons.eco_outlined,
                        'irrigation' => Icons.water_drop_outlined,
                        _ => Icons.devices,
                      };
                      return ListTile(
                        contentPadding: EdgeInsets.zero,
                        leading: CircleAvatar(child: Icon(icon, size: 20)),
                        title: Text(app.pick(zone), style: const TextStyle(fontWeight: FontWeight.w600)),
                        subtitle: Text(type.toUpperCase(), style: const TextStyle(fontSize: 12)),
                        trailing: StatusBadge(
                          label: online ? app.tr('Online') : app.tr('Offline'),
                          tone: online ? BadgeTone.emerald : BadgeTone.rose,
                        ),
                        onTap: () => widget.onNavigate(route),
                      );
                    }).toList(),
                  ),
          ),
          const SizedBox(height: 16),
          SectionCard(
            title: app.tr('Active alerts'),
            trailing: TextButton(onPressed: () => widget.onNavigate('/alerts'), child: Text(app.tr('All'))),
            child: _alerts.isEmpty
                ? Text(app.tr('No data yet.'))
                : Column(
                    children: _alerts.map((a) {
                      final alert = a as Map<String, dynamic>;
                      final sev = (alert['severity'] ?? 'info').toString();
                      final details = alert['details'] as Map<String, dynamic>? ?? {};
                      return ListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text(app.pick(details), style: const TextStyle(fontWeight: FontWeight.w600)),
                        subtitle: Text((alert['raised_at'] ?? '').toString()),
                        trailing: StatusBadge(
                          label: sev.toUpperCase(),
                          tone: sev == 'critical' ? BadgeTone.rose : (sev == 'warning' ? BadgeTone.amber : BadgeTone.blue),
                        ),
                        onTap: () => widget.onNavigate('/alerts'),
                      );
                    }).toList(),
                  ),
          ),
        ],
      ),
    );
  }
}

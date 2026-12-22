import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'alerts_screen.dart';
import 'cameras_screen.dart';
import 'farm_screen.dart';
import 'schedules_screen.dart';

/// Answers the first question of the day: is everything fine?
class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key, required this.onAlerts, required this.onPlace});

  final VoidCallback onAlerts;
  final void Function(Place place) onPlace;

  @override
  Widget build(BuildContext context) => LiveList<(List<Json>, Json)>(
        events: const ['device.', 'sensor.', 'alert.', 'hydro.', 'irrigation.'],
        load: (api) async {
          final res = await Future.wait([api.request('/zones'), api.request('/alerts?status=active&page_size=3')]);
          return (asList(res[0]), asMap(res[1]));
        },
        builder: (context, data, reload) {
          final app = AppScope.of(context);
          final (zones, page) = data;
          final alerts = asList(page['items']);
          final total = (page['total'] as num?)?.toInt() ?? alerts.length;
          return [
            _Hero(zones: zones, alerts: total),
            if (alerts.isNotEmpty) ...[
              SectionTitle(app.tr('Needs attention'), action: app.tr('See all'), onAction: onAlerts),
              for (final a in alerts) AlertCard(a, onChanged: reload, compact: true, onTap: onAlerts),
            ],
            SectionTitle(app.tr('My places')),
            if (zones.isEmpty)
              EmptyState(icon: Icons.map_outlined, title: app.tr('No places yet'), text: app.tr('An admin adds zones and devices.'))
            else
              Tiles(children: [for (final z in zones) _ZoneTile(z)]),
            SectionTitle(app.tr('Shortcuts')),
            Tiles(
              children: [
                _Shortcut(Icons.videocam_rounded, app.tr('Cameras'), Tone.info, () => openPage(context, app.tr('Cameras'), const CamerasScreen())),
                _Shortcut(Icons.schedule_rounded, app.tr('Schedules'), Tone.warn, () => openPage(context, app.tr('Schedules'), const SchedulesScreen())),
              ],
            ),
          ];
        },
      );
}

class _Hero extends StatelessWidget {
  const _Hero({required this.zones, required this.alerts});

  final List<Json> zones;
  final int alerts;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final nodes = [for (final z in zones) ...asList(z['nodes'])];
    final offline = nodes.where((n) => n['online'] != true).length;
    final fine = alerts == 0 && offline == 0;
    final now = Format.farmNow();
    final hello = now.hour < 12 ? 'Good morning' : (now.hour < 18 ? 'Good afternoon' : 'Good evening');
    const soft = Color(0xD9FFFFFF);
    Widget number(String value, String label) => Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(value, style: const TextStyle(fontSize: 22, height: 1.3, fontWeight: FontWeight.w800, color: Colors.white)),
              Text(label, style: const TextStyle(fontSize: 12, height: 1.4, color: soft)),
            ],
          ),
        );
    return AppCard(
      gradient: ShfTheme.hero,
      padding: EdgeInsets.zero,
      child: Stack(
        children: [
          const Positioned(right: -26, top: -22, child: Icon(Icons.eco_rounded, size: 170, color: Color(0x14FFFFFF))),
          Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('${app.tr(hello)} · ${app.day(now)}', style: const TextStyle(fontSize: 13, height: 1.4, color: soft)),
                Text('${app.user?['display_name'] ?? app.user?['username'] ?? ''}', maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 22, height: 1.4, fontWeight: FontWeight.w700, color: Colors.white)),
                const SizedBox(height: 14),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  decoration: BoxDecoration(color: const Color(0x24FFFFFF), borderRadius: BorderRadius.circular(16)),
                  child: Row(
                    children: [
                      Icon(fine ? Icons.check_circle_rounded : Icons.warning_rounded, color: fine ? const Color(0xFF6EE7B7) : const Color(0xFFFCD34D)),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          fine ? app.tr('Everything is fine') : (alerts > 0 ? app.tr('Some things need your attention') : app.tr('Some devices are offline')),
                          style: const TextStyle(fontSize: 15, height: 1.4, fontWeight: FontWeight.w600, color: Colors.white),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    number('${nodes.length - offline}/${nodes.length}', app.tr('Devices online')),
                    number('$alerts', app.tr('Active alerts')),
                    number('${zones.length}', app.tr('Zones')),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _ZoneTile extends StatelessWidget {
  const _ZoneTile(this.zone);

  final Json zone;

  /// The one value that matters most, and a second line.
  (String, String) _summary(AppState app, Place? place) {
    final nodes = asList(zone['nodes']);
    if (nodes.isEmpty) return ('–', app.tr('No device yet'));
    String value(String key, int digits, String unit) {
      final r = reading(nodes.first, key);
      return r == null || r.fault ? '–' : '${r.value.toStringAsFixed(digits)}$unit';
    }

    switch (place) {
      case Place.house:
        final outputs = asList(zone['outputs']);
        final on = outputs.where((o) => o['on'] == true).length;
        return (on == 0 ? app.tr('All off') : app.tr('On: {n}', {'n': on}), app.tr('Appliances: {n}', {'n': outputs.length}));
      case Place.poultry:
        return (value('temperature', 1, ' °C'), '${app.tr('Humidity')} ${value('humidity', 0, ' %')}');
      case Place.hydroponic:
        return ('pH ${value('ph', 1, '')}', 'EC ${value('ec', 1, '')} · ${app.tr('Tank')} ${value('level', 0, ' %')}');
      case Place.irrigation:
        final beds = asList(asMap(zone['irrigation'])['beds']);
        final on = beds.where((b) => b['state'] == 'watering').length;
        return (on > 0 ? app.tr('Watering') : app.tr('Not watering'), app.tr('Beds: {n}', {'n': beds.length}));
      case null:
        return ('–', '');
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final place = Place.of(zone['type']);
    final nodes = asList(zone['nodes']);
    final online = nodes.isNotEmpty && nodes.every((n) => n['online'] == true);
    final (value, more) = _summary(app, place);
    return AppCard(
      onTap: () => openPage(context, app.pick(zone), ZoneScreen('${zone['id']}')),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              IconBubble(place?.icon ?? Icons.devices_rounded, color: place?.color(context) ?? Tone.neutral.color(context)),
              const Spacer(),
              if (nodes.isNotEmpty) Icon(online ? Icons.wifi_rounded : Icons.wifi_off_rounded, size: 20, color: (online ? Tone.good : Tone.bad).color(context), semanticLabel: online ? app.tr('Online') : app.tr('Offline')),
            ],
          ),
          const SizedBox(height: 12),
          Muted(app.pick(zone)),
          Text(value, style: const TextStyle(fontSize: 20, height: 1.35, fontWeight: FontWeight.w700)),
          Muted(more, size: 12),
        ],
      ),
    );
  }
}

class _Shortcut extends StatelessWidget {
  const _Shortcut(this.icon, this.label, this.tone, this.onTap);

  final IconData icon;
  final String label;
  final Tone tone;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => AppCard(
        onTap: onTap,
        padding: const EdgeInsets.all(14),
        child: Row(
          children: [
            IconBubble(icon, color: tone.color(context), size: 40),
            const SizedBox(width: 10),
            Expanded(child: Text(label, style: const TextStyle(fontSize: 14, height: 1.4, fontWeight: FontWeight.w600))),
          ],
        ),
      );
}

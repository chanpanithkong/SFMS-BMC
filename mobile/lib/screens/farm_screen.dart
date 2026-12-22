import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'house_screen.dart';
import 'hydroponics_screen.dart';
import 'irrigation_screen.dart';
import 'poultry_screen.dart';

const _events = ['device.', 'sensor.', 'hydro.', 'irrigation.', 'command.'];

/// The cards of one zone. The answer of /zones already holds every detail.
List<Widget> zoneCards(Json zone, Future<void> Function() reload) => switch (Place.of(zone['type'])) {
      Place.house => [HouseCard(zone, reload: reload)],
      Place.poultry => [PoultryCard(asMap(zone['poultry']), reload: reload)],
      Place.hydroponic => [HydroCard(asMap(zone['hydro']), reload: reload)],
      Place.irrigation => [IrrigationCard(asMap(zone['irrigation']), reload: reload)],
      null => const [],
    };

/// All zones of one kind, with buttons for the kinds at the top.
class FarmScreen extends StatelessWidget {
  const FarmScreen({super.key, required this.place, required this.onPlace});

  final Place? place;
  final void Function(Place place) onPlace;

  @override
  Widget build(BuildContext context) => LiveList<List<Json>>(
        events: _events,
        load: (api) async => asList(await api.request('/zones')),
        builder: (context, zones, reload) {
          final app = AppScope.of(context);
          final there = [for (final p in Place.values) if (zones.any((z) => z['type'] == p.type)) p];
          if (there.isEmpty) {
            return [EmptyState(icon: Icons.map_outlined, title: app.tr('No places yet'), text: app.tr('An admin adds zones and devices.'))];
          }
          final now = there.contains(place) ? place! : there.first;
          return [
            Row(
              children: [
                for (final (i, p) in there.indexed) ...[if (i > 0) const SizedBox(width: 8), Expanded(child: _PlaceButton(p, selected: p == now, onTap: () => onPlace(p)))],
              ],
            ),
            for (final z in zones)
              if (z['type'] == now.type) ...zoneCards(z, reload),
          ];
        },
      );
}

class _PlaceButton extends StatelessWidget {
  const _PlaceButton(this.place, {required this.selected, required this.onTap});

  final Place place;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final color = place.color(context);
    return Semantics(
      button: true,
      selected: selected,
      child: AppCard(
        onTap: onTap,
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 10),
        border: selected ? color : null,
        child: Column(
          children: [
            IconBubble(place.icon, color: selected ? color : Theme.of(context).colorScheme.onSurfaceVariant, size: 38),
            const SizedBox(height: 6),
            FittedBox(
              fit: BoxFit.scaleDown,
              child: Text(AppScope.of(context).tr(place.label), style: TextStyle(fontSize: 12, height: 1.5, fontWeight: selected ? FontWeight.w700 : FontWeight.w500, color: selected ? color : null)),
            ),
          ],
        ),
      ),
    );
  }
}

/// One zone, opened from the home page.
class ZoneScreen extends StatelessWidget {
  const ZoneScreen(this.id, {super.key});

  final String id;

  @override
  Widget build(BuildContext context) => LiveList<List<Json>>(
        events: _events,
        load: (api) async => [for (final z in asList(await api.request('/zones'))) if (z['id'] == id) z],
        builder: (context, zones, reload) => [
          if (zones.isEmpty) EmptyState(icon: Icons.map_outlined, title: AppScope.of(context).tr('This place was removed')),
          for (final z in zones) ...zoneCards(z, reload),
        ],
      );
}

/// Notes that every kind of zone can have: no device, offline, maintenance mode.
List<Widget> nodeNotices(BuildContext context, Json node) {
  final app = AppScope.of(context);
  if (node.isEmpty) return [Notice(app.tr('No device yet'), tone: Tone.info, icon: Icons.memory_rounded)];
  final maintenance = (asMap(node['state'])['maintenance_sec'] as num? ?? 0) > 0;
  return [
    if (node['online'] != true) Notice(app.tr('The device is offline. Last seen: {time}', {'time': app.ago(node['last_seen_at'])}), tone: Tone.bad, icon: Icons.wifi_off_rounded),
    if (maintenance) Notice(app.tr('Maintenance mode'), icon: Icons.build_rounded),
  ];
}

/// Puts the same space between the parts of a card.
List<Widget> spaced(List<Widget> children, [double gap = 14]) => [
      for (final (i, c) in children.indexed) ...[if (i > 0) SizedBox(height: gap), c],
    ];

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'farm_screen.dart';
import 'house_screen.dart';

class PoultryCard extends StatelessWidget {
  const PoultryCard(this.zone, {super.key, required this.reload});

  final Json zone;
  final Future<void> Function() reload;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final node = asMap(zone['node']);
    final settings = asMap(zone['settings']);
    final color = Place.poultry.color(context);
    final rules = (asMap(node['state'])['failsafes'] as List? ?? const []).toSet();
    Widget metric(String key, String label, IconData icon, Tone tone, int digits, String unit) {
      final r = reading(node, key);
      return Metric(icon: icon, label: app.tr(label), color: tone.color(context), value: r == null ? '–' : (r.fault ? app.tr('Sensor fault') : '${r.value.toStringAsFixed(digits)} $unit'));
    }

    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: spaced([
          CardHeader(
            icon: Place.poultry.icon,
            color: color,
            title: app.pick(zone),
            subtitle: zone['flock_day'] == null ? null : app.tr('Day {n} of the flock', {'n': zone['flock_day']}),
            trailing: node.isEmpty ? null : OnlineBadge(node['online'] == true),
          ),
          ...nodeNotices(context, node),
          for (final r in rules) Notice(app.tr(failsafes[r] ?? 'A safety rule is active'), icon: Icons.shield_rounded),
          if (node.isNotEmpty)
            Tiles(
              gap: 10,
              children: [
                metric('temperature', 'Air temperature', Icons.thermostat_rounded, Tone.warn, 1, '°C'),
                metric('humidity', 'Humidity', Icons.water_drop_outlined, Tone.info, 0, '%'),
                metric('brooder_temp', 'Brooder temperature', Icons.egg_alt_rounded, Tone.warn, 1, '°C'),
                metric('water_temp', 'Drinking water temperature', Icons.local_drink_rounded, Tone.info, 1, '°C'),
              ],
            ),
          Muted(app.tr('The fan starts at {on} °C and stops at {off} °C. The heat lamp keeps {lamp} °C.', {
            'on': settings['fan_on'] ?? '–',
            'off': settings['fan_off'] ?? '–',
            'lamp': asMap(node['state'])['setpoint'] ?? settings['lamp_setpoint'] ?? '–',
          })),
          for (final o in asList(zone['outputs'])) _OutputRow(o, reload: reload),
        ]),
      ),
    );
  }
}

/// Automatic, on or off. By hand it always ends after a time, then the coop is automatic again.
class _OutputRow extends StatefulWidget {
  const _OutputRow(this.output, {required this.reload});

  final Json output;
  final Future<void> Function() reload;

  @override
  State<_OutputRow> createState() => _OutputRowState();
}

class _OutputRowState extends State<_OutputRow> {
  bool _busy = false;

  Future<void> _choose(String action) async {
    final app = AppScope.read(context);
    final o = widget.output;
    final body = <String, Object>{'action': action};
    if (action != 'auto') {
      final minutes = await minutesSheet(
        context,
        title: '${app.pick(o)}: ${app.tr(actions[action]!)}',
        icon: outputIcon(o['type']),
        color: Place.poultry.color(context),
        action: app.tr(actions[action]!),
        max: 720,
        initial: 60,
        text: app.tr('Then it is automatic again.'),
        warning: o['type'] == 'heat_lamp' && action == 'on' ? app.tr('The safety rules for heat stay active.') : null,
      );
      if (minutes == null) return;
      body['duration_sec'] = minutes * 60;
    }
    if (!mounted) return;
    setState(() => _busy = true);
    await act(context, (api) => api.request('/devices/${o['id']}/commands', method: 'POST', body: body), done: app.tr('Done'));
    await widget.reload();
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final o = widget.output;
    final on = o['on'] == true;
    final byHand = o['source'] == 'override';
    final ready = o['online'] == true && o['is_enabled'] != false && o['maintenance'] != true && !_busy;
    final left = (o['remaining_sec'] as num?)?.toInt() ?? 0;
    final cs = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: cs.surfaceContainerHighest.withValues(alpha: 0.7), borderRadius: BorderRadius.circular(18)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              IconBubble(outputIcon(o['type']), color: on ? Place.poultry.color(context) : cs.onSurfaceVariant, size: 40),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(app.pick(o), style: const TextStyle(fontSize: 15, height: 1.4, fontWeight: FontWeight.w700)),
                    if (byHand && left > 0)
                      Countdown(seconds: left, since: o['state_ts'], style: TextStyle(fontSize: 13, color: cs.onSurfaceVariant))
                    else
                      Muted(app.tr(sources[o['source']] ?? failsafes[o['source']] ?? 'Waiting for the device')),
                  ],
                ),
              ),
              StatusBadge(on ? app.tr('On') : app.tr('Off'), tone: on ? Tone.good : Tone.neutral),
            ],
          ),
          if (app.can('control')) ...[
            const SizedBox(height: 10),
            SegmentedButton<String>(
              showSelectedIcon: false,
              segments: [
                ButtonSegment(value: 'auto', label: Text(app.tr('Auto'))),
                ButtonSegment(value: 'on', label: Text(app.tr('On'))),
                ButtonSegment(value: 'off', label: Text(app.tr('Off'))),
              ],
              emptySelectionAllowed: true,
              selected: {byHand ? (on ? 'on' : 'off') : 'auto'},
              // Pressing the chosen one again gives an empty set: that sets a new time for it
              onSelectionChanged: ready ? (s) => _choose(s.isEmpty ? (byHand ? (on ? 'on' : 'off') : 'auto') : s.first) : null,
            ),
          ],
        ],
      ),
    );
  }
}

import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'farm_screen.dart';

class IrrigationCard extends StatelessWidget {
  const IrrigationCard(this.zone, {super.key, required this.reload});

  final Json zone;
  final Future<void> Function() reload;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final node = asMap(zone['node']);
    final status = asMap(zone['status']);
    final beds = asList(zone['beds']);
    final active = beds.any((b) => _isActive(b));
    final pump = (status['source'] ?? asMap(zone['settings'])['source']) != 'mains';
    final hold = (status['rain_hold_sec'] as num?)?.toInt() ?? 0;
    return Column(
      children: spaced([
        AppCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: spaced([
              CardHeader(icon: Place.irrigation.icon, color: Place.irrigation.color(context), title: app.pick(zone), trailing: node.isEmpty ? null : OnlineBadge(node['online'] == true)),
              ...nodeNotices(context, node),
              if (status['leak'] == true) Notice(app.tr('Water leak: flow with all valves closed'), tone: Tone.bad),
              if (pump && status['tank'] == 'low') Notice(app.tr('Tank water low: no watering'), tone: Tone.bad, icon: Icons.water_drop_outlined),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  StatusBadge(pump ? app.tr('Water from the pump') : app.tr('Water from the mains'), tone: Tone.info, icon: Icons.water_rounded),
                  if (status['pump'] == true) StatusBadge(app.tr('Pump running'), tone: Tone.good, icon: Icons.cyclone_rounded),
                  if (status['rain'] == true)
                    StatusBadge(app.tr('Raining'), tone: Tone.info, icon: Icons.umbrella_rounded)
                  else if (hold > 0)
                    StatusBadge(app.tr('Waiting after rain: {time}', {'time': app.clock(hold)}), tone: Tone.info, icon: Icons.umbrella_rounded),
                ],
              ),
              if (active && app.can('control'))
                BusyButton(
                  label: app.tr('Stop all watering'),
                  icon: Icons.stop_rounded,
                  danger: true,
                  expand: true,
                  onPressed: () async {
                    await act(context, (api) => api.request('/irrigation/zones/${zone['id']}/stop-all', method: 'POST'), done: app.tr('Watering stopped.'));
                    await reload();
                  },
                ),
            ]),
          ),
        ),
        if (beds.isEmpty) EmptyState(icon: Icons.grass_rounded, title: app.tr('No beds yet'), text: app.tr('An admin adds bed valves under Devices.')),
        for (final b in beds) _BedCard(zone, b, reload: reload),
      ]),
    );
  }
}

bool _isActive(Json bed) => const {'queued', 'opening', 'watering', 'closing', 'soaking'}.contains(bed['state']);

class _BedCard extends StatelessWidget {
  const _BedCard(this.zone, this.bed, {required this.reload});

  final Json zone;
  final Json bed;
  final Future<void> Function() reload;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final node = asMap(zone['node']);
    final settings = asMap(bed['settings']);
    final state = '${bed['state'] ?? 'idle'}';
    final active = _isActive(bed);
    final watering = state == 'watering';
    final color = Place.irrigation.color(context);
    final left = (bed['remaining_sec'] as num?)?.toInt() ?? 0;
    final next = bed['next'] is List && (bed['next'] as List).isNotEmpty ? (bed['next'] as List).first : null;
    final ready = node['online'] == true && bed['is_enabled'] != false;
    final path = '/irrigation/zones/${zone['id']}/beds/${bed['id']}';
    return AppCard(
      border: watering ? color : null,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: spaced([
          CardHeader(
            icon: Icons.grass_rounded,
            color: watering ? color : Tone.good.color(context),
            title: app.pick(bed),
            subtitle: app.tr(bedModes[settings['mode']] ?? 'By the clock'),
            trailing: StatusBadge(bed['is_enabled'] == false ? app.tr('Disabled') : app.tr(bedStates[state] ?? 'Idle'), tone: watering ? Tone.good : (active ? Tone.info : Tone.neutral)),
          ),
          _Moisture(bed, settings),
          Muted([
            app.tr('Today {used} of {limit} min', {'used': ((bed['used_sec'] as num? ?? 0) / 60).round(), 'limit': settings['daily_limit_min'] ?? '–'}),
            if (next != null) app.tr('Next {time}', {'time': app.dateTime(next)}),
          ].join('  ·  ')),
          if (active && left > 0) Countdown(seconds: left, since: asMap(node['state'])['ts'], style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: color)),
          if (app.can('control'))
            active
                ? BusyButton(
                    label: app.tr('Stop'),
                    icon: Icons.stop_rounded,
                    danger: true,
                    onPressed: !ready
                        ? null
                        : () async {
                            await act(context, (api) => api.request('$path/stop', method: 'POST'), done: app.tr('Watering stopped.'));
                            await reload();
                          },
                  )
                : BusyButton(
                    label: app.tr('Water now'),
                    icon: Icons.water_drop_rounded,
                    tonal: true,
                    onPressed: !ready
                        ? null
                        : () async {
                            final minutes = await minutesSheet(
                              context,
                              title: '${app.tr('Water now')}: ${app.pick(bed)}',
                              icon: Icons.water_drop_rounded,
                              color: color,
                              action: app.tr('Water now'),
                              max: math.min(60, (settings['run_limit_min'] as num?)?.toInt() ?? 60),
                              text: app.tr('The valve closes by itself.'),
                            );
                            if (minutes == null || !context.mounted) return;
                            await act(context, (api) => api.request('$path/run', method: 'POST', body: {'duration_sec': minutes * 60}), done: app.tr('Watering started.'));
                            await reload();
                          },
                  ),
        ], 12),
      ),
    );
  }
}

/// How wet the soil is. The two marks are where watering starts and stops.
class _Moisture extends StatelessWidget {
  const _Moisture(this.bed, this.settings);

  final Json bed;
  final Json settings;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    if (bed['probe'] == null) return Muted(app.tr('No soil probe'));
    final value = (bed['moisture'] as num?)?.toDouble();
    if (bed['moisture_fault'] == true || value == null) return Align(alignment: Alignment.centerLeft, child: StatusBadge(app.tr('Probe fault'), tone: Tone.bad));
    final start = (settings['start_pct'] as num? ?? 0).toDouble(), stop = (settings['stop_pct'] as num? ?? 100).toDouble();
    final dry = value < start;
    final cs = Theme.of(context).colorScheme;
    return Column(
      children: [
        Row(
          children: [
            Expanded(child: Muted(app.tr('Soil moisture'))),
            Text('${value.toStringAsFixed(0)} %', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
            const SizedBox(width: 8),
            StatusBadge(dry ? app.tr('Dry') : app.tr('Moist'), tone: dry ? Tone.warn : Tone.good),
          ],
        ),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: LayoutBuilder(
            builder: (context, box) => Stack(
              children: [
                Container(height: 12, color: cs.surfaceContainerHighest),
                AnimatedContainer(duration: const Duration(milliseconds: 500), height: 12, width: box.maxWidth * (value / 100).clamp(0, 1), color: dry ? const Color(0xFFD97706) : const Color(0xFF0EA5E9)),
                if (settings['mode'] != 'timer')
                  for (final mark in [start, stop]) Positioned(left: box.maxWidth * mark / 100, child: Container(width: 2, height: 12, color: cs.onSurface.withValues(alpha: 0.6))),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'farm_screen.dart';

class HydroCard extends StatelessWidget {
  const HydroCard(this.zone, {super.key, required this.reload});

  final Json zone;
  final Future<void> Function() reload;

  double _set(String key, double other) => (asMap(zone['settings'])[key] as num?)?.toDouble() ?? other;

  Future<void> _circulation(BuildContext context, String action) async {
    final app = AppScope.read(context);
    final run = action == 'run';
    int? minutes;
    if (action != 'resume') {
      minutes = await minutesSheet(
        context,
        title: run ? app.tr('Run the pump') : app.tr('Pause the pump'),
        icon: run ? Icons.play_arrow_rounded : Icons.pause_rounded,
        color: Place.hydroponic.color(context),
        action: run ? app.tr('Run the pump') : app.tr('Pause the pump'),
        max: run ? 60 : math.min(30, _set('max_interruption_min', 15).toInt()),
        text: app.tr('Then the programme goes on by itself.'),
      );
      if (minutes == null || !context.mounted) return;
    }
    await act(
      context,
      (api) => api.request('/hydroponics/zones/${zone['id']}/circulation/$action', method: 'POST', body: minutes == null ? null : {'duration_sec': minutes * 60}),
      done: app.tr('Done'),
    );
    await reload();
  }

  Future<void> _dose(BuildContext context) async {
    final app = AppScope.read(context);
    final choice = await showSheet<(String, int)>(context, builder: (_) => _DoseSheet(app.pick(zone)));
    if (choice == null || !context.mounted) return;
    final (channel, seconds) = choice;
    final ok = await confirmSheet(
      context,
      icon: Icons.science_rounded,
      title: app.tr('Add {liquid}?', {'liquid': app.tr(liquids[channel]!)}),
      text: app.tr('The pump runs for {n} seconds and adds {liquid} to {zone}. This cannot be undone.', {'n': seconds, 'liquid': app.tr(liquids[channel]!), 'zone': app.pick(zone)}),
      action: app.tr('Add now'),
    );
    if (!ok || !context.mounted) return;
    await act(context, (api) => api.request('/hydroponics/zones/${zone['id']}/dose', method: 'POST', body: {'channel': channel, 'duration_sec': seconds, 'confirmed': true}), done: app.tr('Done'));
    await reload();
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final node = asMap(zone['node']);
    final state = asMap(node['state']);
    final circulation = asMap(state['circulation']);
    final supply = asMap(state['supply']);
    final running = circulation['on'] == true;
    final byHand = circulation['state'] == 'paused' || circulation['state'] == 'manual_run';
    final left = (circulation['remaining_sec'] as num?)?.toInt() ?? 0;
    final online = node['online'] == true;
    final level = reading(node, 'level');
    final litres = zone['level_litres'] as num?;
    final color = Place.hydroponic.color(context);
    Widget bar(String key, String label, double low, double high, double min, double max, String unit, int digits) {
      final r = reading(node, key);
      return RangeBar(label: label, value: r?.value, fault: r?.fault ?? false, low: low, high: high, min: min, max: max, unit: unit, digits: digits);
    }

    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: spaced([
          CardHeader(icon: Place.hydroponic.icon, color: color, title: app.pick(zone), trailing: node.isEmpty ? null : OnlineBadge(online)),
          ...nodeNotices(context, node),
          if (state['tank'] == 'low') Notice(app.tr('The tank water is low. Fill the tank.'), tone: Tone.bad, icon: Icons.water_drop_outlined),
          if (state['flow_fault'] == true) Notice(app.tr('The pump is on, but no water flows.'), tone: Tone.bad),
          if (supply['mains'] == false) Notice(app.tr('No mains power: running on the battery'), icon: Icons.battery_alert_rounded),
          if (node.isNotEmpty) ...[
            Row(
              children: [
                _Tank(level == null || level.fault ? null : level.value, low: state['tank'] == 'low'),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Muted(app.tr('Tank level')),
                      Text(level == null || level.fault ? '–' : '${level.value.toStringAsFixed(0)} %', style: const TextStyle(fontSize: 26, height: 1.3, fontWeight: FontWeight.w800)),
                      if (litres != null) Muted(app.tr('about {n} litres', {'n': litres.round()})),
                      const SizedBox(height: 10),
                      StatusBadge(
                        app.tr(circulationStates[circulation['state']] ?? 'Waiting for the device'),
                        tone: running ? Tone.good : (circulation['state'] == 'off_interval' ? Tone.info : Tone.warn),
                        icon: running ? Icons.cyclone_rounded : Icons.pause_circle_outline_rounded,
                      ),
                      if (left > 0) Padding(padding: const EdgeInsets.only(top: 4), child: Countdown(seconds: left, since: state['ts'], style: const TextStyle(fontSize: 13))),
                    ],
                  ),
                ),
              ],
            ),
            bar('ph', 'pH', _set('ph_min', 5.5), _set('ph_max', 6.5), 4, 8, '', 2),
            bar('ec', 'EC', _set('ec_min', 1.2), _set('ec_max', 1.8), 0, math.max(3, _set('ec_max', 1.8) * 1.5), ' mS/cm', 2),
            bar('solution_temp', app.tr('Water'), 0, _set('temp_warning', 28), 10, 40, ' °C', 1),
          ],
          if (app.can('circulation') && node.isNotEmpty)
            byHand
                ? BusyButton(label: app.tr('Back to the programme'), icon: Icons.autorenew_rounded, expand: true, onPressed: online ? () => _circulation(context, 'resume') : null)
                : Row(
                    children: [
                      Expanded(child: BusyButton(label: app.tr('Run'), icon: Icons.play_arrow_rounded, tonal: true, onPressed: online ? () => _circulation(context, 'run') : null)),
                      const SizedBox(width: 10),
                      Expanded(child: BusyButton(label: app.tr('Pause'), icon: Icons.pause_rounded, tonal: true, onPressed: online ? () => _circulation(context, 'pause') : null)),
                    ],
                  ),
          if (app.can('dose') && node.isNotEmpty)
            OutlinedButton.icon(onPressed: online ? () => _dose(context) : null, icon: const Icon(Icons.science_outlined), label: Text(app.tr('Add nutrients or pH liquid'))),
        ]),
      ),
    );
  }
}

/// The tank as a picture: the water stands as high as in the real one.
class _Tank extends StatelessWidget {
  const _Tank(this.percent, {required this.low});

  final double? percent;
  final bool low;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final water = low ? Tone.bad.color(context) : const Color(0xFF0EA5E9);
    return ExcludeSemantics(
      child: Container(
        width: 92,
        height: 118,
        decoration: BoxDecoration(color: cs.surfaceContainerHighest, border: Border.all(color: cs.outline, width: 2), borderRadius: const BorderRadius.vertical(top: Radius.circular(10), bottom: Radius.circular(24))),
        clipBehavior: Clip.antiAlias,
        child: percent == null
            ? Icon(Icons.question_mark_rounded, color: cs.onSurfaceVariant)
            : TweenAnimationBuilder<double>(
                tween: Tween(end: (percent! / 100).clamp(0.0, 1.0)),
                duration: const Duration(milliseconds: 900),
                curve: Curves.easeOutCubic,
                builder: (_, value, _) => CustomPaint(painter: _Water(value, water), size: Size.infinite),
              ),
      ),
    );
  }
}

class _Water extends CustomPainter {
  _Water(this.level, this.color);

  final double level;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    for (final (shift, alpha) in const [(0.0, 0.35), (math.pi, 0.8)]) {
      final path = Path()..moveTo(0, size.height);
      for (var x = 0.0; x <= size.width; x += 2) {
        path.lineTo(x, size.height * (1 - level) + math.sin(x / size.width * 2 * math.pi + shift) * 3);
      }
      path
        ..lineTo(size.width, size.height)
        ..close();
      canvas.drawPath(path, Paint()..color = color.withValues(alpha: alpha));
    }
  }

  @override
  bool shouldRepaint(_Water old) => old.level != level || old.color != color;
}

class _DoseSheet extends StatefulWidget {
  const _DoseSheet(this.zone);

  final String zone;

  @override
  State<_DoseSheet> createState() => _DoseSheetState();
}

class _DoseSheetState extends State<_DoseSheet> {
  String? _channel;
  double _seconds = 2;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: spaced([
        CardHeader(icon: Icons.science_rounded, color: Place.hydroponic.color(context), title: app.tr('Add nutrients or pH liquid'), subtitle: widget.zone),
        Tiles(
          gap: 10,
          children: [
            for (final MapEntry(:key, :value) in liquids.entries)
              ChoiceChip(
                label: SizedBox(width: double.infinity, child: Text(app.tr(value), textAlign: TextAlign.center)),
                labelPadding: const EdgeInsets.symmetric(vertical: 8),
                showCheckmark: false,
                selected: _channel == key,
                onSelected: (_) => setState(() => _channel = key),
              ),
          ],
        ),
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(app.tr('{n} seconds', {'n': _seconds.round()}), style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
            Slider(value: _seconds, min: 1, max: 10, divisions: 9, label: '${_seconds.round()}', onChanged: (v) => setState(() => _seconds = v)),
            Muted(app.tr('Start small. Wait until the water is mixed, then look at the value again.')),
          ],
        ),
        FilledButton(onPressed: _channel == null ? null : () => Navigator.pop(context, (_channel!, _seconds.round())), child: Text(app.tr('Next'))),
      ], 16),
    );
  }
}

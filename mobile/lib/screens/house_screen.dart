import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'farm_screen.dart';

IconData outputIcon(Object? type) => switch (type) {
      'lamp' || 'lights' => Icons.lightbulb_rounded,
      'fan' => Icons.air_rounded,
      'heat_lamp' => Icons.local_fire_department_rounded,
      'bed' => Icons.grass_rounded,
      _ => Icons.power_rounded,
    };

class HouseCard extends StatelessWidget {
  const HouseCard(this.zone, {super.key, required this.reload});

  final Json zone;
  final Future<void> Function() reload;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final outputs = asList(zone['outputs']);
    final nodes = asList(zone['nodes']);
    final on = outputs.where((o) => o['on'] == true).length;
    final lights = outputs.any((o) => o['on'] == true && (o['type'] == 'lamp' || o['type'] == 'fan'));
    return Column(
      children: spaced([
        AppCard(
          child: Column(
            children: spaced([
              CardHeader(
                icon: Place.house.icon,
                color: Place.house.color(context),
                title: app.pick(zone),
                subtitle: on == 0 ? app.tr('All off') : app.tr('On: {n}', {'n': on}),
              ),
              if (nodes.isEmpty) ...nodeNotices(context, const {}),
              for (final n in nodes) ...nodeNotices(context, n),
              if (app.can('control') && lights)
                BusyButton(
                  label: app.tr('Turn off all lamps and fans'),
                  icon: Icons.power_settings_new_rounded,
                  tonal: true,
                  expand: true,
                  onPressed: () async {
                    await act(context, (api) async {
                      final failed = asList(asMap(await api.request('/zones/${zone['id']}/all-off', method: 'POST'))['failed']);
                      if (!context.mounted) return;
                      failed.isEmpty
                          ? showMessage(context, app.tr('All lamps and fans are off.'))
                          : showMessage(context, app.tr('Not switched off: {names}', {'names': failed.map(app.pick).join(', ')}), error: true);
                    });
                    await reload();
                  },
                ),
            ]),
          ),
        ),
        if (outputs.isEmpty)
          EmptyState(icon: Icons.lightbulb_outline_rounded, title: app.tr('No appliances yet'), text: app.tr('An admin adds lamps and fans under Devices.'))
        else
          Tiles(children: [for (final o in outputs) _SwitchTile(o, reload: reload)]),
      ]),
    );
  }
}

/// A big button for one lamp, fan or appliance: it glows when it is on.
class _SwitchTile extends StatefulWidget {
  const _SwitchTile(this.output, {required this.reload});

  final Json output;
  final Future<void> Function() reload;

  @override
  State<_SwitchTile> createState() => _SwitchTileState();
}

class _SwitchTileState extends State<_SwitchTile> {
  bool _busy = false;

  Future<void> _press() async {
    final app = AppScope.read(context);
    final o = widget.output;
    final path = '/devices/${o['id']}';
    final on = o['on'] == true;
    final body = <String, Object>{'action': on ? 'off' : 'on'};
    final strong = !on && o['safety_class'] == 'high_power';
    if (strong) {
      final max = ((o['max_runtime_sec'] as num?)?.toInt() ?? 3600) ~/ 60;
      final minutes = await minutesSheet(
        context,
        title: app.pick(o),
        icon: outputIcon(o['type']),
        color: Place.house.color(context),
        action: app.tr('Turn on'),
        max: max,
        initial: max,
        text: app.tr('Then the device switches it off by itself.'),
        warning: app.tr('Make sure that the appliance is ready and that nothing near it can burn.'),
      );
      if (minutes == null) return;
      body['duration_sec'] = minutes * 60;
    }
    if (!mounted) return;
    setState(() => _busy = true);
    await act(context, (api) async {
      if (strong) body['token'] = asMap(await api.request('$path/confirm', method: 'POST'))['token'] as String;
      await api.request('$path/commands', method: 'POST', body: body);
    });
    await widget.reload();
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final o = widget.output;
    final on = o['on'] == true;
    final online = o['online'] == true;
    final ready = online && o['is_enabled'] != false && o['maintenance'] != true && app.can('control') && !_busy;
    final color = Place.house.color(context);
    final cs = Theme.of(context).colorScheme;
    final left = (o['remaining_sec'] as num?)?.toInt() ?? 0;
    final small = TextStyle(fontSize: 13, height: 1.4, fontWeight: FontWeight.w600, color: on ? color : cs.onSurfaceVariant);
    return Semantics(
      button: true,
      toggled: on,
      enabled: ready,
      child: Opacity(
        opacity: online && o['is_enabled'] != false ? 1 : 0.6,
        child: AppCard(
          onTap: ready ? _press : null,
          border: on ? color : null,
          gradient: on ? LinearGradient(colors: [Color.alphaBlend(color.withValues(alpha: 0.24), cs.surface), Color.alphaBlend(color.withValues(alpha: 0.08), cs.surface)], begin: Alignment.topLeft, end: Alignment.bottomRight) : null,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  IconBubble(outputIcon(o['type']), color: on ? color : cs.onSurfaceVariant),
                  const Spacer(),
                  if (_busy)
                    const SizedBox.square(dimension: 22, child: CircularProgressIndicator(strokeWidth: 2.5))
                  else
                    ExcludeFocus(child: IgnorePointer(child: ExcludeSemantics(child: Switch(value: on, onChanged: ready ? (_) {} : null)))),
                ],
              ),
              const SizedBox(height: 12),
              Text(app.pick(o), style: const TextStyle(fontSize: 15, height: 1.4, fontWeight: FontWeight.w700)),
              if (!online)
                Text(app.tr('Offline'), style: small.copyWith(color: Tone.bad.color(context)))
              else if (o['is_enabled'] == false)
                Text(app.tr('Disabled'), style: small)
              else if (on && left > 0)
                Countdown(seconds: left, since: o['state_ts'], style: small)
              else
                Text(o['cutoff'] == true ? app.tr('Stopped at its time limit') : (on ? app.tr('On') : app.tr('Off')), style: small),
              if (on && sources[o['source']] != null && o['source'] == 'button') Muted(app.tr(sources['button']!), size: 12),
            ],
          ),
        ),
      ),
    );
  }
}

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'house_screen.dart';

class SchedulesScreen extends StatelessWidget {
  const SchedulesScreen({super.key});

  @override
  Widget build(BuildContext context) => LiveList<List<Json>>(
        events: const ['schedule.'],
        load: (api) async => asList(await api.request('/schedules'))..sort((a, b) => '${a['time_local']}'.compareTo('${b['time_local']}')),
        builder: (context, items, reload) {
          final app = AppScope.of(context);
          return [
            if (items.isEmpty) EmptyState(icon: Icons.event_available_rounded, title: app.tr('No schedules yet'), text: app.tr('Add schedules on the website. They then work by themselves.')),
            for (final s in items) _ScheduleCard(s, key: ValueKey(s['id']), reload: reload),
          ];
        },
      );
}

class _ScheduleCard extends StatefulWidget {
  const _ScheduleCard(this.schedule, {super.key, required this.reload});

  final Json schedule;
  final Future<void> Function() reload;

  @override
  State<_ScheduleCard> createState() => _ScheduleCardState();
}

class _ScheduleCardState extends State<_ScheduleCard> {
  bool? _wanted; // shown at once, until the server has answered

  Future<void> _toggle(bool on) async {
    setState(() => _wanted = on);
    await act(context, (api) => api.request('/schedules/${widget.schedule['id']}', method: 'PATCH', body: {'is_enabled': on}));
    await widget.reload();
    if (mounted) setState(() => _wanted = null);
  }

  Future<void> _delete() async {
    final app = AppScope.read(context);
    final s = widget.schedule;
    final ok = await confirmSheet(
      context,
      icon: Icons.delete_outline_rounded,
      title: app.tr('Delete this schedule?'),
      text: '${app.pick(asMap(s['device']))} · ${s['time_local']}',
      action: app.tr('Delete'),
      danger: true,
    );
    if (!ok || !mounted) return;
    await act(context, (api) => api.request('/schedules/${s['id']}', method: 'DELETE'), done: app.tr('Deleted'));
    await widget.reload();
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final s = widget.schedule;
    final cs = Theme.of(context).colorScheme;
    final on = _wanted ?? s['is_enabled'] == true;
    final may = app.can('schedules') && (s['safety_class'] != 'high_power' || app.can('schedules.high_power'));
    final chosen = (s['days_of_week'] as List? ?? const []).toSet();
    final next = s['next'] is List && (s['next'] as List).isNotEmpty ? (s['next'] as List).first : null;
    final minutes = ((s['duration_sec'] as num?) ?? 0) ~/ 60;
    final place = Place.of(asMap(s['zone'])['type']);
    return Opacity(
      opacity: on ? 1 : 0.65,
      child: AppCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(child: Text('${s['time_local']}', style: const TextStyle(fontSize: 34, height: 1.2, fontWeight: FontWeight.w800))),
                if (may) Switch(value: on, onChanged: _wanted == null ? _toggle : null) else StatusBadge(on ? app.tr('On') : app.tr('Off'), tone: on ? Tone.good : Tone.neutral),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                for (var d = 1; d <= 7; d++)
                  Expanded(
                    child: Container(
                      margin: const EdgeInsets.symmetric(horizontal: 2),
                      padding: const EdgeInsets.symmetric(vertical: 5),
                      alignment: Alignment.center,
                      decoration: BoxDecoration(color: chosen.contains(d) ? cs.primaryContainer : cs.surfaceContainerHighest.withValues(alpha: 0.6), borderRadius: BorderRadius.circular(10)),
                      child: FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Text(
                          app.tr(days[d - 1]),
                          semanticsLabel: chosen.contains(d) ? app.tr(days[d - 1]) : '',
                          style: TextStyle(fontSize: 11, height: 1.5, fontWeight: chosen.contains(d) ? FontWeight.w700 : FontWeight.w400, color: chosen.contains(d) ? cs.onPrimaryContainer : cs.onSurfaceVariant),
                        ),
                      ),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 14),
            CardHeader(
              icon: outputIcon(s['device_type']),
              color: place?.color(context) ?? cs.primary,
              title: app.pick(asMap(s['device'])),
              subtitle: [
                app.tr(actions[s['action']] ?? 'Turn on'),
                if (minutes > 0) app.tr('{n} min', {'n': minutes}),
                app.pick(asMap(s['zone'])),
              ].join(' · '),
              trailing: may ? IconButton(tooltip: app.tr('Delete'), icon: const Icon(Icons.delete_outline_rounded), onPressed: _delete) : null,
            ),
            if (on && next != null) ...[const SizedBox(height: 8), Muted(app.tr('Next {time}', {'time': app.dateTime(next)}))],
          ],
        ),
      ),
    );
  }
}

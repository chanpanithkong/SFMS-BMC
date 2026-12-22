import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';

class AlertsScreen extends StatefulWidget {
  const AlertsScreen({super.key});

  @override
  State<AlertsScreen> createState() => _AlertsScreenState();
}

class _AlertsScreenState extends State<AlertsScreen> {
  String _status = 'active';

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 4, 16, 4),
          child: SizedBox(
            width: double.infinity,
            child: SegmentedButton<String>(
              showSelectedIcon: false,
              segments: [ButtonSegment(value: 'active', label: Text(app.tr('Active'))), ButtonSegment(value: 'past', label: Text(app.tr('Past')))],
              selected: {_status},
              onSelectionChanged: (s) => setState(() => _status = s.first),
            ),
          ),
        ),
        Expanded(
          child: LiveList<List<Json>>(
            key: ValueKey(_status),
            events: const ['alert.'],
            load: (api) async => asList(asMap(await api.request('/alerts?status=$_status&page_size=50'))['items']),
            builder: (context, items, reload) => [
              if (items.isEmpty)
                _status == 'active'
                    ? EmptyState(icon: Icons.verified_rounded, tone: Tone.good, title: app.tr('Everything is fine'), text: app.tr('There are no active alerts.'))
                    : EmptyState(icon: Icons.history_rounded, title: app.tr('No past alerts')),
              for (final a in items) AlertCard(a, onChanged: reload),
            ],
          ),
        ),
      ],
    );
  }
}

class AlertCard extends StatelessWidget {
  const AlertCard(this.alert, {super.key, required this.onChanged, this.compact = false, this.onTap});

  final Json alert;
  final Future<void> Function() onChanged;
  final bool compact;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final details = asMap(alert['details']);
    final names = asMap(details['names']);
    String name(String kind) => app.pick({'name_en': names['${kind}_en'], 'name_km': names['${kind}_km']});
    final place = [name('zone'), name('device')].where((n) => n.isNotEmpty).join(' · ');
    final (tone, icon) = switch (alert['severity']) {
      'critical' => (Tone.bad, Icons.error_rounded),
      'warning' => (Tone.warn, Icons.warning_rounded),
      _ => (Tone.info, Icons.info_rounded),
    };
    final hint = '${details[app.lang == 'km' ? 'hint_km' : 'hint_en'] ?? ''}';
    final value = details['value'];
    final photos = [for (final p in asList(alert['photos'])) if (p['id'] != null) p];
    final active = alert['cleared_at'] == null;
    return AppCard(
      onTap: onTap,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              IconBubble(icon, color: tone.color(context)),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(app.pick(details), style: const TextStyle(fontSize: 16, height: 1.4, fontWeight: FontWeight.w700)),
                    if (place.isNotEmpty) Muted(place),
                    Muted(active ? app.ago(alert['raised_at']) : '${app.dateTime(alert['raised_at'])} → ${app.dateTime(alert['cleared_at'])}'),
                  ],
                ),
              ),
            ],
          ),
          if (!compact) ...[
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                StatusBadge(app.tr(severityNames[alert['severity']] ?? 'Info'), tone: tone),
                if (value is num) StatusBadge('${value.toStringAsFixed(value == value.roundToDouble() ? 0 : 2)} ${details['unit'] ?? ''}'.trim(), icon: Icons.straighten_rounded),
                if (!active) StatusBadge(app.tr('Ended'), tone: Tone.good, icon: Icons.check_rounded),
                if (alert['acked_at'] != null)
                  StatusBadge(alert['acked_by'] == null ? app.tr('Acknowledged') : app.tr('Seen by {name}', {'name': alert['acked_by']}), tone: Tone.good, icon: Icons.done_all_rounded),
              ],
            ),
            if (hint.isNotEmpty) ...[const SizedBox(height: 12), Notice(hint, tone: Tone.info, icon: Icons.lightbulb_outline_rounded)],
            for (final p in photos) ...[
              const SizedBox(height: 12),
              PhotoTile(path: '/camera-photos/${p['id']}', title: app.pick(p), time: app.dateTime(p['ts'])),
            ],
            if (active && alert['acked_at'] == null && app.can('alerts.ack')) ...[
              const SizedBox(height: 14),
              BusyButton(
                label: app.tr('I have seen it'),
                icon: Icons.done_rounded,
                tonal: true,
                expand: true,
                onPressed: () async {
                  await act(context, (api) => api.request('/alerts/${alert['id']}/ack', method: 'POST'));
                  await onChanged();
                },
              ),
            ],
          ],
        ],
      ),
    );
  }
}

/// A camera picture with its name and time. Tap it for the whole screen.
class PhotoTile extends StatelessWidget {
  const PhotoTile({super.key, required this.path, required this.title, required this.time});

  final String path;
  final String title;
  final String time;

  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(18),
        child: AspectRatio(
          aspectRatio: 16 / 9,
          child: Stack(
            fit: StackFit.expand,
            children: [
              AuthPhoto(path, label: title),
              Positioned(
                left: 0,
                right: 0,
                bottom: 0,
                child: Container(
                  padding: const EdgeInsets.fromLTRB(12, 20, 12, 8),
                  decoration: const BoxDecoration(gradient: LinearGradient(colors: [Colors.transparent, Color(0xB3000000)], begin: Alignment.topCenter, end: Alignment.bottomCenter)),
                  child: Text('$title · $time', style: const TextStyle(fontSize: 12, height: 1.4, fontWeight: FontWeight.w600, color: Colors.white)),
                ),
              ),
              Material(
                type: MaterialType.transparency,
                child: InkWell(
                  onTap: () => Navigator.of(context).push(
                    MaterialPageRoute<void>(
                      builder: (_) => Scaffold(
                        backgroundColor: Colors.black,
                        appBar: AppBar(backgroundColor: Colors.black, foregroundColor: Colors.white, title: Text('$title · $time', style: const TextStyle(fontSize: 15, color: Colors.white))),
                        body: InteractiveViewer(maxScale: 5, child: SizedBox.expand(child: AuthPhoto(path, label: title, fit: BoxFit.contain))),
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      );
}

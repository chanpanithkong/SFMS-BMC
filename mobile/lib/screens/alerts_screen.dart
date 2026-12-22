import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../widgets/ui_kit.dart';

class AlertsScreen extends StatefulWidget {
  const AlertsScreen({super.key});

  @override
  State<AlertsScreen> createState() => _AlertsScreenState();
}

class _AlertsScreenState extends State<AlertsScreen> {
  List<Map<String, dynamic>> _items = [];
  bool _activeOnly = true;
  bool _loading = true;
  bool _busy = false;
  StreamSubscription? _sub;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_sub == null) {
      _sub = AppScope.of(context).events.listen((e) {
        if ((e['event'] ?? '').toString().startsWith('alert.')) _load(silent: true);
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
    if (!silent) setState(() => _loading = true);
    try {
      final path = _activeOnly ? '/alerts?active=true&page_size=50' : '/alerts?page_size=50';
      final page = await app.api.request(path) as Map<String, dynamic>;
      if (!mounted) return;
      setState(() {
        _items = (page['items'] as List<dynamic>? ?? []).whereType<Map<String, dynamic>>().toList();
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  Future<void> _ack(String id) async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request('/alerts/$id/ack', method: 'POST');
      await _load(silent: true);
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
          child: Row(
            children: [
              SegmentedButton<bool>(
                segments: [
                  ButtonSegment(value: true, label: Text(app.tr('Active'))),
                  ButtonSegment(value: false, label: Text(app.tr('All'))),
                ],
                selected: {_activeOnly},
                onSelectionChanged: (s) {
                  setState(() => _activeOnly = s.first);
                  _load();
                },
                showSelectedIcon: false,
              ),
            ],
          ),
        ),
        Expanded(
          child: _loading
              ? const Center(child: CircularProgressIndicator())
              : _items.isEmpty
                  ? Center(child: Text(app.tr('No data yet.')))
                  : RefreshIndicator(
                      onRefresh: _load,
                      child: ListView.separated(
                        padding: const EdgeInsets.all(16),
                        itemCount: _items.length,
                        separatorBuilder: (_, _) => const SizedBox(height: 10),
                        itemBuilder: (context, i) {
                          final a = _items[i];
                          final sev = (a['severity'] ?? 'info').toString();
                          final details = a['details'] as Map<String, dynamic>? ?? {};
                          final acked = a['acked_at'] != null;
                          final photos = (a['photos'] as List<dynamic>? ?? []).whereType<Map<String, dynamic>>().where((p) => p['id'] != null).toList();
                          return Card(
                            child: Padding(
                              padding: const EdgeInsets.all(14),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      StatusBadge(
                                        label: sev.toUpperCase(),
                                        tone: sev == 'critical' ? BadgeTone.rose : (sev == 'warning' ? BadgeTone.amber : BadgeTone.blue),
                                      ),
                                      const SizedBox(width: 8),
                                      Expanded(
                                        child: Text(app.pick(details), style: const TextStyle(fontWeight: FontWeight.w700)),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 6),
                                  Text((a['raised_at'] ?? '').toString(), style: Theme.of(context).textTheme.bodySmall),
                                  if (photos.isNotEmpty) ...[
                                    const SizedBox(height: 10),
                                    AuthPhotoView(apiPath: '/camera-photos/${photos.first['id']}', height: 150),
                                  ],
                                  if (!acked && a['cleared_at'] == null && app.can('control')) ...[
                                    const SizedBox(height: 10),
                                    Align(
                                      alignment: Alignment.centerRight,
                                      child: FilledButton.tonal(
                                        onPressed: _busy ? null : () => _ack(a['id'].toString()),
                                        child: Text(app.tr('Acknowledge')),
                                      ),
                                    ),
                                  ] else if (acked) ...[
                                    const SizedBox(height: 6),
                                    StatusBadge(label: app.tr('Acknowledged'), tone: BadgeTone.emerald),
                                  ],
                                ],
                              ),
                            ),
                          );
                        },
                      ),
                    ),
        ),
      ],
    );
  }
}

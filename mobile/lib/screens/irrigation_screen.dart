import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../widgets/ui_kit.dart';

class IrrigationScreen extends StatefulWidget {
  const IrrigationScreen({super.key});

  @override
  State<IrrigationScreen> createState() => _IrrigationScreenState();
}

class _IrrigationScreenState extends State<IrrigationScreen> {
  List<Map<String, dynamic>> _zones = [];
  bool _loading = true;
  bool _busy = false;
  StreamSubscription? _sub;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_sub == null) {
      _sub = AppScope.of(context).events.listen((_) => _load(silent: true));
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
      final all = await app.api.request('/zones') as List<dynamic>;
      final irr = all.whereType<Map<String, dynamic>>().where((z) => z['type'] == 'irrigation').toList();
      final detailed = <Map<String, dynamic>>[];
      for (final z in irr) {
        detailed.add(await app.api.request('/irrigation/${z['id']}') as Map<String, dynamic>);
      }
      if (!mounted) return;
      setState(() {
        _zones = detailed;
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  Future<void> _bedAction(String zoneId, String bedId, bool run) async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request(
        '/irrigation/$zoneId/beds/$bedId/${run ? 'run' : 'stop'}',
        method: 'POST',
        body: run ? {'minutes': 10} : null,
      );
      await _load(silent: true);
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _stopAll(String zoneId) async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request('/irrigation/$zoneId/stop-all', method: 'POST');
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
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_zones.isEmpty) return Center(child: Text(app.tr('No data yet.')));

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _zones.length,
        separatorBuilder: (_, _) => const SizedBox(height: 14),
        itemBuilder: (context, i) {
          final z = _zones[i];
          final status = z['status'] as Map<String, dynamic>? ?? {};
          final beds = (z['beds'] as List<dynamic>? ?? []).whereType<Map<String, dynamic>>().toList();
          return SectionCard(
            title: app.pick(z),
            trailing: app.can('control')
                ? OutlinedButton(
                    onPressed: _busy ? null : () => _stopAll(z['id'].toString()),
                    child: Text(app.tr('Stop all')),
                  )
                : null,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    StatusBadge(label: 'Pump: ${status['pump'] == true ? 'ON' : 'OFF'}', tone: status['pump'] == true ? BadgeTone.emerald : BadgeTone.slate),
                    if (status['tank'] != null)
                      StatusBadge(label: 'Tank: ${status['tank']}', tone: status['tank'] == 'low' ? BadgeTone.rose : BadgeTone.emerald),
                    if (status['rain'] == true) const StatusBadge(label: 'Rain', tone: BadgeTone.blue),
                    if (status['leak'] == true) const StatusBadge(label: 'Leak!', tone: BadgeTone.rose),
                  ],
                ),
                const SizedBox(height: 10),
                ...beds.map((b) {
                  final state = (b['state'] ?? 'idle').toString();
                  final active = state == 'watering' || state == 'opening' || state == 'queued';
                  final moist = b['moisture'];
                  return ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(app.pick(b), style: const TextStyle(fontWeight: FontWeight.w600)),
                    subtitle: Text('$state${moist is num ? ' · ${moist.toStringAsFixed(0)}%' : ''}'),
                    trailing: app.can('control')
                        ? (active
                            ? OutlinedButton(onPressed: _busy ? null : () => _bedAction(z['id'].toString(), b['id'].toString(), false), child: Text(app.tr('Stop')))
                            : FilledButton.tonal(onPressed: _busy ? null : () => _bedAction(z['id'].toString(), b['id'].toString(), true), child: Text(app.tr('Water now'))))
                        : StatusBadge(label: state, tone: active ? BadgeTone.emerald : BadgeTone.slate),
                  );
                }),
              ],
            ),
          );
        },
      ),
    );
  }
}

import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../widgets/ui_kit.dart';

class HydroponicsScreen extends StatefulWidget {
  const HydroponicsScreen({super.key});

  @override
  State<HydroponicsScreen> createState() => _HydroponicsScreenState();
}

class _HydroponicsScreenState extends State<HydroponicsScreen> {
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
      final hydro = all.whereType<Map<String, dynamic>>().where((z) => z['type'] == 'hydroponic').toList();
      final detailed = <Map<String, dynamic>>[];
      for (final z in hydro) {
        detailed.add(await app.api.request('/hydroponics/zones/${z['id']}') as Map<String, dynamic>);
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

  Future<void> _circulation(String zoneId, String action) async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request('/hydroponics/zones/$zoneId/circulation/$action', method: 'POST', body: action == 'run' ? {'minutes': 15} : (action == 'pause' ? {'minutes': 15} : null));
      await _load(silent: true);
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _doseDialog(String zoneId) async {
    final app = AppScope.of(context);
    String channel = 'ph_up';
    final secCtrl = TextEditingController(text: '5');
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: Text(app.tr('Dose')),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<String>(
                initialValue: channel,
                items: const [
                  DropdownMenuItem(value: 'ph_up', child: Text('pH Up')),
                  DropdownMenuItem(value: 'ph_down', child: Text('pH Down')),
                  DropdownMenuItem(value: 'nutrient_a', child: Text('Nutrient A')),
                  DropdownMenuItem(value: 'nutrient_b', child: Text('Nutrient B')),
                ],
                onChanged: (v) => setS(() => channel = v ?? 'ph_up'),
              ),
              const SizedBox(height: 12),
              TextField(controller: secCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Seconds')),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(app.tr('Cancel'))),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(app.tr('Dose'))),
          ],
        ),
      ),
    );
    if (ok == true) {
      setState(() => _busy = true);
      try {
        await app.api.request('/hydroponics/zones/$zoneId/dose', method: 'POST', body: {
          'channel': channel,
          'duration_sec': int.tryParse(secCtrl.text) ?? 5,
        });
        await _load(silent: true);
      } catch (e) {
        if (mounted) showApiSnack(context, e, isError: true);
      } finally {
        if (mounted) setState(() => _busy = false);
      }
    }
  }

  String _val(Map<String, dynamic>? node, String key, {int digits = 2, String unit = ''}) {
    final r = (node?['readings'] as Map<String, dynamic>?)?[key] as Map<String, dynamic>?;
    final v = r?['value'];
    if (v is num) return '${v.toStringAsFixed(digits)}$unit';
    return '–';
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
          final node = z['node'] as Map<String, dynamic>?;
          final online = node?['online'] == true;
          final state = node?['state'] as Map<String, dynamic>? ?? {};
          final circ = state['circulation'] as Map<String, dynamic>? ?? {};
          final supply = state['supply'] as Map<String, dynamic>? ?? {};
          final tankOk = state['tank'] != 'low';
          return SectionCard(
            title: app.pick(z),
            subtitle: 'Pump: ${circ['on'] == true ? 'ON' : 'OFF'} · Mains: ${supply['mains'] == false ? 'OFF' : 'OK'}',
            trailing: StatusBadge(label: online ? app.tr('Online') : app.tr('Offline'), tone: online ? BadgeTone.emerald : BadgeTone.rose),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    StatusBadge(label: 'pH ${_val(node, 'ph', digits: 2)}', tone: BadgeTone.emerald),
                    StatusBadge(label: 'EC ${_val(node, 'ec', digits: 2, unit: ' mS')}', tone: BadgeTone.blue),
                    StatusBadge(label: 'Temp ${_val(node, 'solution_temp', digits: 1, unit: ' °C')}', tone: BadgeTone.amber),
                    StatusBadge(label: 'Level ${_val(node, 'level', digits: 0, unit: '%')}', tone: tankOk ? BadgeTone.slate : BadgeTone.rose),
                    if (supply['battery_v'] is num)
                      StatusBadge(label: 'Bat ${(supply['battery_v'] as num).toStringAsFixed(1)} V', tone: BadgeTone.slate),
                  ],
                ),
                if (app.can('control')) ...[
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      FilledButton.tonal(onPressed: _busy ? null : () => _circulation(z['id'].toString(), 'run'), child: Text(app.tr('Run'))),
                      OutlinedButton(onPressed: _busy ? null : () => _circulation(z['id'].toString(), 'pause'), child: Text(app.tr('Pause'))),
                      OutlinedButton(onPressed: _busy ? null : () => _circulation(z['id'].toString(), 'resume'), child: Text(app.tr('Resume'))),
                      OutlinedButton.icon(
                        onPressed: _busy ? null : () => _doseDialog(z['id'].toString()),
                        icon: const Icon(Icons.science_outlined, size: 16),
                        label: Text(app.tr('Dose')),
                      ),
                    ],
                  ),
                ],
              ],
            ),
          );
        },
      ),
    );
  }
}

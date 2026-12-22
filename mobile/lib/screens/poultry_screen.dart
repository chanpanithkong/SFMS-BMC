import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../widgets/ui_kit.dart';

class PoultryScreen extends StatefulWidget {
  const PoultryScreen({super.key});

  @override
  State<PoultryScreen> createState() => _PoultryScreenState();
}

class _PoultryScreenState extends State<PoultryScreen> {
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
      final poultryZones = all.whereType<Map<String, dynamic>>().where((z) => z['type'] == 'poultry').toList();
      final detailed = <Map<String, dynamic>>[];
      for (final z in poultryZones) {
        final d = await app.api.request('/poultry/zones/${z['id']}') as Map<String, dynamic>;
        detailed.add(d);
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

  Future<void> _cmd(String deviceId, String action) async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request('/devices/$deviceId/commands', method: 'POST', body: {'action': action});
      await _load(silent: true);
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  String _reading(Map<String, dynamic>? node, String key, String unit) {
    final r = (node?['readings'] as Map<String, dynamic>?)?[key] as Map<String, dynamic>?;
    final v = r?['value'];
    if (v is num) return '${v.toStringAsFixed(1)} $unit';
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
          final outputs = (z['outputs'] as List<dynamic>? ?? []).whereType<Map<String, dynamic>>().toList();
          final settings = z['settings'] as Map<String, dynamic>? ?? {};
          return SectionCard(
            title: app.pick(z),
            subtitle: 'Fan ${settings['fan_on'] ?? '–'}/${settings['fan_off'] ?? '–'} °C · Lamp ${settings['lamp_setpoint'] ?? '–'} °C',
            trailing: StatusBadge(label: online ? app.tr('Online') : app.tr('Offline'), tone: online ? BadgeTone.emerald : BadgeTone.rose),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    StatusBadge(label: 'Air ${_reading(node, 'air_temp', '°C')}', tone: BadgeTone.blue, icon: Icons.thermostat),
                    StatusBadge(label: 'RH ${_reading(node, 'humidity', '%')}', tone: BadgeTone.blue, icon: Icons.water_drop_outlined),
                    StatusBadge(label: 'Brooder ${_reading(node, 'brooder_temp', '°C')}', tone: BadgeTone.amber, icon: Icons.wb_sunny_outlined),
                    StatusBadge(label: 'Water ${_reading(node, 'water_temp', '°C')}', tone: BadgeTone.slate),
                  ],
                ),
                const SizedBox(height: 12),
                ...outputs.map((o) {
                  final isOn = o['on'] == true;
                  return ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(app.pick(o), style: const TextStyle(fontWeight: FontWeight.w600)),
                    subtitle: Text('${isOn ? 'ON' : 'OFF'} · ${o['source'] ?? 'auto'}'),
                    trailing: app.can('control')
                        ? Wrap(
                            spacing: 4,
                            children: [
                              OutlinedButton(onPressed: _busy ? null : () => _cmd(o['id'].toString(), 'on'), child: const Text('ON')),
                              OutlinedButton(onPressed: _busy ? null : () => _cmd(o['id'].toString(), 'off'), child: const Text('OFF')),
                              TextButton(onPressed: _busy ? null : () => _cmd(o['id'].toString(), 'auto'), child: Text(app.tr('Auto'))),
                            ],
                          )
                        : StatusBadge(label: isOn ? 'ON' : 'OFF', tone: isOn ? BadgeTone.emerald : BadgeTone.slate),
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

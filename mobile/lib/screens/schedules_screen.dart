import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../widgets/ui_kit.dart';

class SchedulesScreen extends StatefulWidget {
  const SchedulesScreen({super.key});

  @override
  State<SchedulesScreen> createState() => _SchedulesScreenState();
}

class _SchedulesScreenState extends State<SchedulesScreen> {
  List<Map<String, dynamic>> _schedules = [];
  bool _loading = true;
  bool _busy = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _schedules.isEmpty) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final list = await app.api.request('/schedules') as List<dynamic>;
      if (!mounted) return;
      setState(() {
        _schedules = list.whereType<Map<String, dynamic>>().toList();
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  Future<void> _toggle(Map<String, dynamic> s, bool enabled) async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request('/schedules/${s['id']}', method: 'PATCH', body: {'is_enabled': enabled});
      await _load();
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _delete(Map<String, dynamic> s) async {
    final app = AppScope.of(context);
    final ok = await showConfirmDialog(context, title: app.tr('Delete'), message: '${app.pick(s['device'] as Map<String, dynamic>?)} @ ${s['time_local']}', danger: true);
    if (!ok) return;
    setState(() => _busy = true);
    try {
      await app.api.request('/schedules/${s['id']}', method: 'DELETE');
      await _load();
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
    if (_schedules.isEmpty) return Center(child: Text(app.tr('No data yet.')));

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _schedules.length,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (context, i) {
          final s = _schedules[i];
          final device = s['device'] as Map<String, dynamic>?;
          final zone = s['zone'] as Map<String, dynamic>?;
          final enabled = s['is_enabled'] == true;
          return Card(
            child: ListTile(
              title: Text('${app.pick(device)} · ${s['time_local']} (${(s['action'] ?? '').toString().toUpperCase()})',
                  style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Text(app.pick(zone)),
              trailing: app.can('control')
                  ? Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Switch(value: enabled, onChanged: _busy ? null : (v) => _toggle(s, v)),
                        IconButton(icon: const Icon(Icons.delete_outline), onPressed: _busy ? null : () => _delete(s)),
                      ],
                    )
                  : StatusBadge(label: enabled ? 'ON' : 'OFF', tone: enabled ? BadgeTone.emerald : BadgeTone.slate),
            ),
          );
        },
      ),
    );
  }
}

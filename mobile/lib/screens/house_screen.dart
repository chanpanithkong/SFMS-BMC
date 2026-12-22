import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/api_client.dart';
import '../core/app_state.dart';
import '../widgets/ui_kit.dart';

class HouseScreen extends StatefulWidget {
  const HouseScreen({super.key});

  @override
  State<HouseScreen> createState() => _HouseScreenState();
}

class _HouseScreenState extends State<HouseScreen> {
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
      if (!mounted) return;
      setState(() {
        _zones = all.whereType<Map<String, dynamic>>().where((z) => z['type'] == 'house').toList();
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  Future<void> _sendCommand(Map<String, dynamic> output, String action) async {
    final app = AppScope.of(context);
    final id = output['id'].toString();
    setState(() => _busy = true);
    try {
      await app.api.request('/devices/$id/commands', method: 'POST', body: {'action': action});
      await _load(silent: true);
    } on ApiError catch (e) {
      if (e.code == 'confirmation_required' && mounted) {
        final ok = await showConfirmDialog(
          context,
          title: app.tr('Confirm action'),
          message: '${app.pick(output)}: ${action.toUpperCase()}',
          danger: true,
        );
        if (ok) {
          final conf = await app.api.request('/devices/$id/confirm', method: 'POST') as Map<String, dynamic>;
          await app.api.request('/devices/$id/commands', method: 'POST', body: {
            'action': action,
            'confirmation_token': conf['token'],
          });
          await _load(silent: true);
        }
      } else if (mounted) {
        showApiSnack(context, e, isError: true);
      }
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _allOff(String zoneId) async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request('/zones/$zoneId/all-off', method: 'POST');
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
          final outputs = (z['outputs'] as List<dynamic>? ?? []).whereType<Map<String, dynamic>>().toList();
          return SectionCard(
            title: app.pick(z),
            trailing: app.can('control')
                ? OutlinedButton(
                    onPressed: _busy ? null : () => _allOff(z['id'].toString()),
                    child: Text(app.tr('All off')),
                  )
                : null,
            child: outputs.isEmpty
                ? Text(app.tr('No data yet.'))
                : Column(
                    children: outputs.map((o) {
                      final isOn = o['on'] == true;
                      final online = o['online'] == true;
                      return ListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text(app.pick(o), style: const TextStyle(fontWeight: FontWeight.w600)),
                        subtitle: Text('${o['type'] ?? ''} · ${online ? app.tr('Online') : app.tr('Offline')}'),
                        trailing: app.can('control')
                            ? Switch(
                                value: isOn,
                                onChanged: (!online || _busy) ? null : (v) => _sendCommand(o, v ? 'on' : 'off'),
                              )
                            : StatusBadge(label: isOn ? 'ON' : 'OFF', tone: isOn ? BadgeTone.emerald : BadgeTone.slate),
                      );
                    }).toList(),
                  ),
          );
        },
      ),
    );
  }
}

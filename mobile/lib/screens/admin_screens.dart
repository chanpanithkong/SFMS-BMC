import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';

class AdminOverviewScreen extends StatefulWidget {
  final void Function(String route) onNavigate;
  const AdminOverviewScreen({super.key, required this.onNavigate});

  @override
  State<AdminOverviewScreen> createState() => _AdminOverviewScreenState();
}

class _AdminOverviewScreenState extends State<AdminOverviewScreen> {
  List<dynamic> _devices = [];
  Map<String, dynamic>? _health;
  bool _loading = true;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _health == null) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final res = await Future.wait([
        app.api.request('/admin/devices'),
        app.api.request('/admin/system/health'),
      ]);
      if (!mounted) return;
      setState(() {
        _devices = ((res[0] as Map<String, dynamic>)['items'] as List<dynamic>? ?? []);
        _health = res[1] as Map<String, dynamic>;
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    if (_loading) return const Center(child: CircularProgressIndicator());
    final online = _devices.where((d) => d['online'] == true).length;
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Row(
            children: [
              Expanded(child: StatCard(label: app.tr('Devices online'), value: '$online / ${_devices.length}', icon: Icons.memory, accent: ShfTheme.emerald)),
              const SizedBox(width: 10),
              Expanded(
                child: StatCard(
                  label: app.tr('System health'),
                  value: ((_health?['backup'] as Map<String, dynamic>?)?['status'] ?? 'ok').toString().toUpperCase(),
                  icon: Icons.monitor_heart_outlined,
                  accent: ShfTheme.info,
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          SectionCard(
            title: app.tr('Administration'),
            child: Column(
              children: [
                ListTile(leading: const Icon(Icons.memory), title: Text(app.tr('Devices')), trailing: const Icon(Icons.chevron_right), onTap: () => widget.onNavigate('/admin/devices')),
                ListTile(leading: const Icon(Icons.map_outlined), title: Text(app.tr('Zones')), trailing: const Icon(Icons.chevron_right), onTap: () => widget.onNavigate('/admin/zones')),
                ListTile(leading: const Icon(Icons.videocam_outlined), title: Text(app.tr('Cameras')), trailing: const Icon(Icons.chevron_right), onTap: () => widget.onNavigate('/admin/cameras')),
                ListTile(leading: const Icon(Icons.tune), title: Text(app.tr('Alert rules')), trailing: const Icon(Icons.chevron_right), onTap: () => widget.onNavigate('/admin/alert-rules')),
                ListTile(leading: const Icon(Icons.people_outline), title: Text(app.tr('Users')), trailing: const Icon(Icons.chevron_right), onTap: () => widget.onNavigate('/admin/users')),
                ListTile(leading: const Icon(Icons.receipt_long_outlined), title: Text(app.tr('Audit log')), trailing: const Icon(Icons.chevron_right), onTap: () => widget.onNavigate('/admin/audit-log')),
                ListTile(leading: const Icon(Icons.monitor_heart_outlined), title: Text(app.tr('System health')), trailing: const Icon(Icons.chevron_right), onTap: () => widget.onNavigate('/admin/system')),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class AdminDevicesScreen extends StatefulWidget {
  const AdminDevicesScreen({super.key});

  @override
  State<AdminDevicesScreen> createState() => _AdminDevicesScreenState();
}

class _AdminDevicesScreenState extends State<AdminDevicesScreen> {
  List<Map<String, dynamic>> _items = [];
  bool _loading = true;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _items.isEmpty) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final data = await app.api.request('/admin/devices') as Map<String, dynamic>;
      if (!mounted) return;
      setState(() {
        _items = (data['items'] as List<dynamic>? ?? []).whereType<Map<String, dynamic>>().toList();
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  Future<void> _maintenance(String id, bool enable) async {
    final app = AppScope.of(context);
    try {
      await app.api.request('/admin/devices/$id/maintenance', method: 'POST', body: {'minutes': enable ? 30 : 0});
      await _load();
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    if (_loading) return const Center(child: CircularProgressIndicator());
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _items.length,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (context, i) {
          final d = _items[i];
          final online = d['online'] == true;
          final hb = d['heartbeat'] as Map<String, dynamic>? ?? {};
          final maint = ((d['state'] as Map<String, dynamic>?)?['maintenance_sec'] as num? ?? 0) > 0;
          return Card(
            child: ListTile(
              title: Text(app.pick(d), style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Text('${d['device_uid'] ?? ''} · ${d['type'] ?? ''} · FW ${hb['firmware'] ?? '–'} · RSSI ${hb['rssi'] ?? '–'}'),
              trailing: Wrap(
                spacing: 6,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  StatusBadge(label: online ? app.tr('Online') : app.tr('Offline'), tone: online ? BadgeTone.emerald : BadgeTone.rose),
                  IconButton(
                    tooltip: app.tr('Maintenance'),
                    icon: Icon(Icons.build_circle_outlined, color: maint ? ShfTheme.warning : null),
                    onPressed: () => _maintenance(d['id'].toString(), !maint),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}

class AdminZonesScreen extends StatefulWidget {
  const AdminZonesScreen({super.key});

  @override
  State<AdminZonesScreen> createState() => _AdminZonesScreenState();
}

class _AdminZonesScreenState extends State<AdminZonesScreen> {
  List<Map<String, dynamic>> _items = [];
  bool _loading = true;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _items.isEmpty) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final list = await app.api.request('/admin/zones') as List<dynamic>;
      if (!mounted) return;
      setState(() {
        _items = list.whereType<Map<String, dynamic>>().toList();
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  Future<void> _addZone() async {
    final app = AppScope.of(context);
    final nameCtrl = TextEditingController();
    String type = 'hydroponic';
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: Text(app.tr('Add zone')),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(controller: nameCtrl, decoration: InputDecoration(labelText: app.tr('Name'))),
              const SizedBox(height: 12),
              DropdownButtonFormField<String>(
                initialValue: type,
                items: const [
                  DropdownMenuItem(value: 'hydroponic', child: Text('Hydroponic')),
                  DropdownMenuItem(value: 'house', child: Text('House')),
                  DropdownMenuItem(value: 'poultry', child: Text('Poultry')),
                  DropdownMenuItem(value: 'irrigation', child: Text('Irrigation')),
                ],
                onChanged: (v) => setS(() => type = v ?? 'hydroponic'),
              ),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(app.tr('Cancel'))),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(app.tr('Save'))),
          ],
        ),
      ),
    );
    if (ok == true && nameCtrl.text.trim().isNotEmpty) {
      try {
        await app.api.request('/admin/zones', method: 'POST', body: {'name_en': nameCtrl.text.trim(), 'type': type});
        await _load();
      } catch (e) {
        if (mounted) showApiSnack(context, e, isError: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return Scaffold(
      floatingActionButton: FloatingActionButton.extended(onPressed: _addZone, icon: const Icon(Icons.add), label: Text(app.tr('Add zone'))),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView.separated(
                padding: const EdgeInsets.all(16),
                itemCount: _items.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (context, i) {
                  final z = _items[i];
                  return Card(
                    child: ListTile(
                      title: Text(app.pick(z), style: const TextStyle(fontWeight: FontWeight.w600)),
                      subtitle: Text((z['type'] ?? '').toString().toUpperCase()),
                      trailing: IconButton(
                        icon: const Icon(Icons.delete_outline),
                        onPressed: () async {
                          final ok = await showConfirmDialog(context, title: app.tr('Delete'), message: app.pick(z), danger: true);
                          if (!ok) return;
                          try {
                            await app.api.request('/admin/zones/${z['id']}', method: 'DELETE');
                            await _load();
                          } catch (e) {
                            if (context.mounted) showApiSnack(context, e, isError: true);
                          }
                        },
                      ),
                    ),
                  );
                },
              ),
            ),
    );
  }
}

class AdminCamerasScreen extends StatefulWidget {
  const AdminCamerasScreen({super.key});

  @override
  State<AdminCamerasScreen> createState() => _AdminCamerasScreenState();
}

class _AdminCamerasScreenState extends State<AdminCamerasScreen> {
  List<Map<String, dynamic>> _items = [];
  bool _loading = true;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _items.isEmpty) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final list = await app.api.request('/admin/cameras') as List<dynamic>;
      if (!mounted) return;
      setState(() {
        _items = list.whereType<Map<String, dynamic>>().toList();
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_items.isEmpty) return Center(child: Text(app.tr('No data yet.')));
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _items.length,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (context, i) {
          final c = _items[i];
          return Card(
            child: ListTile(
              title: Text(app.pick(c), style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Text((c['address'] ?? '').toString()),
              trailing: StatusBadge(label: c['is_enabled'] == true ? 'ON' : 'OFF', tone: c['is_enabled'] == true ? BadgeTone.emerald : BadgeTone.slate),
            ),
          );
        },
      ),
    );
  }
}

class AdminAlertRulesScreen extends StatefulWidget {
  const AdminAlertRulesScreen({super.key});

  @override
  State<AdminAlertRulesScreen> createState() => _AdminAlertRulesScreenState();
}

class _AdminAlertRulesScreenState extends State<AdminAlertRulesScreen> {
  List<Map<String, dynamic>> _items = [];
  bool _loading = true;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _items.isEmpty) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final list = await app.api.request('/admin/alert-rules') as List<dynamic>;
      if (!mounted) return;
      setState(() {
        _items = list.whereType<Map<String, dynamic>>().toList();
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    if (_loading) return const Center(child: CircularProgressIndicator());
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _items.length,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (context, i) {
          final r = _items[i];
          final enabled = r['is_enabled'] == true;
          return Card(
            child: ListTile(
              title: Text(app.pick(r), style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Text('${(r['severity'] ?? '').toString().toUpperCase()} · ${r['metric'] ?? r['code'] ?? ''}'),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  OutlinedButton(
                    onPressed: () async {
                      try {
                        await app.api.request('/admin/alert-rules/${r['id']}/test', method: 'POST');
                        if (context.mounted) showApiSnack(context, app.tr('Test alert sent'));
                      } catch (e) {
                        if (context.mounted) showApiSnack(context, e, isError: true);
                      }
                    },
                    child: Text(app.tr('Test')),
                  ),
                  const SizedBox(width: 6),
                  Switch(
                    value: enabled,
                    onChanged: (v) async {
                      try {
                        await app.api.request('/admin/alert-rules/${r['id']}', method: 'PATCH', body: {'is_enabled': v});
                        await _load();
                      } catch (e) {
                        if (context.mounted) showApiSnack(context, e, isError: true);
                      }
                    },
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}

class AdminUsersScreen extends StatefulWidget {
  const AdminUsersScreen({super.key});

  @override
  State<AdminUsersScreen> createState() => _AdminUsersScreenState();
}

class _AdminUsersScreenState extends State<AdminUsersScreen> {
  List<Map<String, dynamic>> _items = [];
  bool _loading = true;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _items.isEmpty) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final list = await app.api.request('/admin/users') as List<dynamic>;
      if (!mounted) return;
      setState(() {
        _items = list.whereType<Map<String, dynamic>>().toList();
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _items.length,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (context, i) {
          final u = _items[i];
          return Card(
            child: ListTile(
              title: Text('${u['display_name'] ?? u['username']} (${u['username']})', style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Wrap(
                spacing: 6,
                runSpacing: 4,
                children: [
                  StatusBadge(label: (u['role'] ?? '').toString().toUpperCase(), tone: BadgeTone.blue),
                  if (u['telegram_linked'] == true) const StatusBadge(label: 'TG', tone: BadgeTone.emerald),
                  if (u['facebook_linked'] == true) const StatusBadge(label: 'FB', tone: BadgeTone.blue),
                  if (u['totp_enabled'] == true) const StatusBadge(label: '2FA', tone: BadgeTone.amber),
                ],
              ),
              trailing: StatusBadge(label: u['is_active'] == true ? 'Active' : 'Disabled', tone: u['is_active'] == true ? BadgeTone.emerald : BadgeTone.rose),
            ),
          );
        },
      ),
    );
  }
}

class AdminAuditLogScreen extends StatefulWidget {
  const AdminAuditLogScreen({super.key});

  @override
  State<AdminAuditLogScreen> createState() => _AdminAuditLogScreenState();
}

class _AdminAuditLogScreenState extends State<AdminAuditLogScreen> {
  List<Map<String, dynamic>> _items = [];
  bool _loading = true;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _items.isEmpty) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final page = await app.api.request('/admin/event-logs?page_size=50') as Map<String, dynamic>;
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

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_items.isEmpty) return Center(child: Text(app.tr('No data yet.')));
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _items.length,
        separatorBuilder: (_, _) => const SizedBox(height: 8),
        itemBuilder: (context, i) {
          final e = _items[i];
          return Card(
            child: ListTile(
              title: Text((e['event_type'] ?? '').toString(), style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Text('${e['actor'] ?? 'system'} · ${e['ts'] ?? ''}'),
              trailing: e['result'] != null ? StatusBadge(label: e['result'].toString()) : null,
            ),
          );
        },
      ),
    );
  }
}

class AdminSystemHealthScreen extends StatefulWidget {
  const AdminSystemHealthScreen({super.key});

  @override
  State<AdminSystemHealthScreen> createState() => _AdminSystemHealthScreenState();
}

class _AdminSystemHealthScreenState extends State<AdminSystemHealthScreen> {
  Map<String, dynamic>? _health;
  bool _loading = true;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _health == null) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final h = await app.api.request('/admin/system/health') as Map<String, dynamic>;
      if (!mounted) return;
      setState(() {
        _health = h;
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  BadgeTone _tone(String status) => switch (status) {
        'ok' => BadgeTone.emerald,
        'warning' => BadgeTone.amber,
        'critical' => BadgeTone.rose,
        _ => BadgeTone.slate,
      };

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    if (_loading) return const Center(child: CircularProgressIndicator());
    final host = (_health?['host'] as Map<String, dynamic>? ?? {});
    final services = (_health?['services'] as Map<String, dynamic>? ?? {});
    final backup = (_health?['backup'] as Map<String, dynamic>? ?? {});

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          SectionCard(
            title: 'Host',
            child: Column(
              children: host.entries.map((e) {
                final item = e.value as Map<String, dynamic>;
                final status = (item['status'] ?? 'unknown').toString();
                return ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(e.key.toUpperCase()),
                  subtitle: item['value'] != null ? Text(item['value'].toString()) : null,
                  trailing: StatusBadge(label: status.toUpperCase(), tone: _tone(status)),
                );
              }).toList(),
            ),
          ),
          const SizedBox(height: 14),
          SectionCard(
            title: 'Services',
            child: Column(
              children: services.entries.map((e) {
                final item = e.value as Map<String, dynamic>;
                final status = (item['status'] ?? 'unknown').toString();
                return ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(e.key.toUpperCase()),
                  trailing: StatusBadge(label: status.toUpperCase(), tone: _tone(status)),
                );
              }).toList(),
            ),
          ),
          const SizedBox(height: 14),
          SectionCard(
            title: 'Backup',
            child: ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text((backup['finished_at'] ?? app.tr('No data yet.')).toString()),
              trailing: StatusBadge(label: (backup['status'] ?? 'unknown').toString().toUpperCase(), tone: _tone((backup['status'] ?? '').toString())),
            ),
          ),
        ],
      ),
    );
  }
}

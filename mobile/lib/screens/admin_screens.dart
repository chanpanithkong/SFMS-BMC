import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'farm_screen.dart';
import 'more_screen.dart';

Tone _healthTone(Object? status) => switch (status) { 'ok' => Tone.good, 'warning' => Tone.warn, 'critical' => Tone.bad, _ => Tone.neutral };

class AdminDevicesScreen extends StatelessWidget {
  const AdminDevicesScreen({super.key});

  @override
  Widget build(BuildContext context) => LiveList<List<Json>>(
        events: const ['device.'],
        load: (api) async => asList(asMap(await api.request('/admin/devices'))['items']),
        builder: (context, devices, reload) {
          final app = AppScope.of(context);
          return [
            if (devices.isEmpty) EmptyState(icon: Icons.memory_rounded, title: app.tr('No devices yet'), text: app.tr('Add devices on the website.')),
            for (final d in devices) _device(context, app, d, reload),
          ];
        },
      );

  Widget _device(BuildContext context, AppState app, Json d, Future<void> Function() reload) {
    final online = d['online'] == true;
    final heart = asMap(d['heartbeat']);
    final maintenance = (asMap(d['state'])['maintenance_sec'] as num? ?? 0) > 0;
    final place = Place.of('${d['type']}'.replaceAll('_node', ''));
    final rssi = heart['rssi'] as num?;
    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: spaced([
          CardHeader(
            icon: place?.icon ?? Icons.memory_rounded,
            color: place?.color(context) ?? Tone.good.color(context),
            title: app.pick(d),
            subtitle: '${app.tr(nodeTypes[d['type']] ?? 'Devices')} · ${d['device_uid'] ?? ''}',
            trailing: OnlineBadge(online),
          ),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              if (!online) StatusBadge(app.ago(d['last_seen_at']), icon: Icons.history_rounded),
              if (online && rssi != null)
                StatusBadge(rssi >= -67 ? app.tr('Strong Wi-Fi') : (rssi >= -78 ? app.tr('Fair Wi-Fi') : app.tr('Weak Wi-Fi')), tone: rssi >= -67 ? Tone.good : (rssi >= -78 ? Tone.warn : Tone.bad), icon: Icons.network_wifi_rounded),
              if (heart['firmware'] != null) StatusBadge('${heart['firmware']}', icon: Icons.system_update_alt_rounded),
              if (maintenance) StatusBadge(app.tr('Maintenance mode'), tone: Tone.warn, icon: Icons.build_rounded),
            ],
          ),
          BusyButton(
            label: maintenance ? app.tr('End maintenance') : app.tr('Start maintenance'),
            icon: Icons.build_rounded,
            tonal: true,
            onPressed: !online
                ? null
                : () async {
                    int? minutes = 0;
                    if (!maintenance) {
                      minutes = await minutesSheet(
                        context,
                        title: app.tr('Start maintenance'),
                        icon: Icons.build_rounded,
                        color: Tone.warn.color(context),
                        action: app.tr('Start maintenance'),
                        max: 120,
                        min: 5,
                        initial: 30,
                        text: app.pick(d),
                        warning: app.tr('This mode does not cut the power. Switch off the manual isolator before you touch any equipment.'),
                      );
                    }
                    if (minutes == null || !context.mounted) return;
                    await act(context, (api) => api.request('/admin/devices/${d['id']}/maintenance', method: 'POST', body: {'minutes': minutes}), done: app.tr('Done'));
                    await reload();
                  },
          ),
        ]),
      ),
    );
  }
}

class AdminZonesScreen extends StatelessWidget {
  const AdminZonesScreen({super.key});

  @override
  Widget build(BuildContext context) => LiveList<List<Json>>(
        load: (api) async => asList(await api.request('/admin/zones')),
        builder: (context, zones, reload) {
          final app = AppScope.of(context);
          return [
            FilledButton.icon(
              onPressed: () async {
                final body = await showSheet<Json>(context, builder: (_) => const _ZoneSheet());
                if (body == null || !context.mounted) return;
                await act(context, (api) => api.request('/admin/zones', method: 'POST', body: body), done: app.tr('Saved'));
                await reload();
              },
              icon: const Icon(Icons.add_rounded),
              label: Text(app.tr('Add zone')),
            ),
            for (final z in zones)
              AppCard(
                child: CardHeader(
                  icon: Place.of(z['type'])?.icon ?? Icons.map_rounded,
                  color: Place.of(z['type'])?.color(context) ?? Tone.good.color(context),
                  title: app.pick(z),
                  subtitle: '${app.tr(Place.of(z['type'])?.label ?? 'Zones')} · ${app.tr('Devices: {n}', {'n': z['device_count'] ?? 0})}',
                  trailing: IconButton(
                    tooltip: app.tr('Delete'),
                    icon: const Icon(Icons.delete_outline_rounded),
                    onPressed: () async {
                      final ok = await confirmSheet(context, icon: Icons.delete_outline_rounded, title: app.tr('Delete this zone?'), text: app.pick(z), action: app.tr('Delete'), danger: true);
                      if (!ok || !context.mounted) return;
                      await act(context, (api) => api.request('/admin/zones/${z['id']}', method: 'DELETE'), done: app.tr('Deleted'));
                      await reload();
                    },
                  ),
                ),
              ),
          ];
        },
      );
}

class _ZoneSheet extends StatefulWidget {
  const _ZoneSheet();

  @override
  State<_ZoneSheet> createState() => _ZoneSheetState();
}

class _ZoneSheetState extends State<_ZoneSheet> {
  final _en = TextEditingController();
  final _km = TextEditingController();
  Place _place = Place.hydroponic;

  @override
  void dispose() {
    _en.dispose();
    _km.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final ready = _en.text.trim().isNotEmpty || _km.text.trim().isNotEmpty;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: spaced([
        CardHeader(icon: _place.icon, color: _place.color(context), title: app.tr('Add zone')),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final p in Place.values)
              ChoiceChip(avatar: Icon(p.icon, size: 18, color: p.color(context)), label: Text(app.tr(p.label)), showCheckmark: false, selected: _place == p, onSelected: (_) => setState(() => _place = p)),
          ],
        ),
        TextField(controller: _en, maxLength: 80, onChanged: (_) => setState(() {}), decoration: InputDecoration(labelText: app.tr('Name in English'), counterText: '')),
        TextField(controller: _km, maxLength: 80, onChanged: (_) => setState(() {}), decoration: InputDecoration(labelText: app.tr('Name in Khmer'), counterText: '')),
        FilledButton(onPressed: ready ? () => Navigator.pop(context, <String, dynamic>{'name_en': _en.text.trim(), 'name_km': _km.text.trim(), 'type': _place.type}) : null, child: Text(app.tr('Save'))),
      ]),
    );
  }
}

class AdminCamerasScreen extends StatelessWidget {
  const AdminCamerasScreen({super.key});

  @override
  Widget build(BuildContext context) => LiveList<Json>(
        events: const ['camera.'],
        load: (api) async => asMap(await api.request('/admin/cameras')),
        builder: (context, data, reload) {
          final app = AppScope.of(context);
          final items = asList(data['items']);
          return [
            if (data['service'] == false) Notice(app.tr('The camera service is not running.'), tone: Tone.bad),
            if (items.isEmpty) EmptyState(icon: Icons.videocam_off_rounded, title: app.tr('No cameras yet'), text: app.tr('Add cameras on the website.')),
            for (final c in items)
              AppCard(
                child: CardHeader(
                  icon: Icons.videocam_rounded,
                  color: Tone.info.color(context),
                  title: app.pick(c),
                  subtitle: '${c['address'] ?? ''}',
                  trailing: c['is_enabled'] == false ? StatusBadge(app.tr('Disabled')) : (c['online'] == null ? StatusBadge(app.tr('Checking')) : OnlineBadge(c['online'] == true)),
                ),
              ),
          ];
        },
      );
}

class AdminAlertRulesScreen extends StatelessWidget {
  const AdminAlertRulesScreen({super.key});

  @override
  Widget build(BuildContext context) => LiveList<List<Json>>(
        load: (api) async => asList(await api.request('/admin/alert-rules')),
        builder: (context, rules, reload) => [
          Muted(AppScope.of(context).tr('Switch a rule off to stop its alerts. The bell sends a test message.')),
          for (final r in rules) _RuleCard(r, key: ValueKey(r['id']), reload: reload),
        ],
      );
}

class _RuleCard extends StatefulWidget {
  const _RuleCard(this.rule, {super.key, required this.reload});

  final Json rule;
  final Future<void> Function() reload;

  @override
  State<_RuleCard> createState() => _RuleCardState();
}

class _RuleCardState extends State<_RuleCard> {
  bool? _wanted;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final r = widget.rule;
    final tone = switch (r['severity']) { 'critical' => Tone.bad, 'warning' => Tone.warn, _ => Tone.info };
    final path = '/admin/alert-rules/${r['id']}';
    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(app.pick(r), style: const TextStyle(fontSize: 15, height: 1.4, fontWeight: FontWeight.w700)),
          const SizedBox(height: 6),
          Row(
            children: [
              StatusBadge(app.tr(severityNames[r['severity']] ?? 'Info'), tone: tone),
              const Spacer(),
              IconButton(
                tooltip: app.tr('Test'),
                icon: const Icon(Icons.notifications_active_outlined),
                onPressed: () => act(context, (api) => api.request('$path/test', method: 'POST'), done: app.tr('Test alert sent')),
              ),
              Switch(
                value: _wanted ?? r['is_enabled'] == true,
                onChanged: _wanted != null
                    ? null
                    : (on) async {
                        setState(() => _wanted = on);
                        await act(context, (api) => api.request(path, method: 'PATCH', body: {'is_enabled': on}));
                        await widget.reload();
                        if (mounted) setState(() => _wanted = null);
                      },
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class AdminUsersScreen extends StatelessWidget {
  const AdminUsersScreen({super.key});

  @override
  Widget build(BuildContext context) => LiveList<List<Json>>(
        load: (api) async => asList(await api.request('/admin/users')),
        builder: (context, users, reload) {
          final app = AppScope.of(context);
          return [
            for (final u in users)
              AppCard(
                child: Row(
                  children: [
                    Avatar(name: '${u['display_name'] ?? u['username']}', size: 48),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('${u['display_name'] ?? u['username']}', style: const TextStyle(fontSize: 15, height: 1.4, fontWeight: FontWeight.w700)),
                          Muted('@${u['username']}'),
                          const SizedBox(height: 6),
                          Wrap(
                            spacing: 6,
                            runSpacing: 6,
                            children: [
                              StatusBadge(app.tr(roleNames[u['role']] ?? 'User'), tone: Tone.info),
                              if (u['is_active'] != true) StatusBadge(app.tr('Disabled'), tone: Tone.bad),
                              if (u['totp_enabled'] == true) StatusBadge(app.tr('Two-step sign-in'), tone: Tone.good, icon: Icons.shield_rounded),
                              if (u['telegram_linked'] == true) const StatusBadge('Telegram', tone: Tone.good),
                              if (u['facebook_linked'] == true) const StatusBadge('Messenger', tone: Tone.good),
                            ],
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
          ];
        },
      );
}

class AdminAuditLogScreen extends StatelessWidget {
  const AdminAuditLogScreen({super.key});

  @override
  Widget build(BuildContext context) => LiveList<List<Json>>(
        load: (api) async => asList(asMap(await api.request('/admin/event-logs?page_size=50'))['items']),
        gap: 8,
        builder: (context, items, reload) {
          final app = AppScope.of(context);
          return [
            if (items.isEmpty) EmptyState(icon: Icons.receipt_long_rounded, title: app.tr('No events yet')),
            for (final e in items)
              AppCard(
                padding: const EdgeInsets.all(14),
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(app.tr(eventGroups['${e['event_type']}'.split('.').first] ?? 'Events'), style: const TextStyle(fontSize: 15, height: 1.4, fontWeight: FontWeight.w700)),
                          Muted('${e['event_type']}', size: 12),
                          Muted('${e['actor'] ?? app.tr('System')} · ${app.ago(e['ts'])}'),
                        ],
                      ),
                    ),
                    if (e['result'] != null) StatusBadge(e['result'] == 'ok' ? app.tr('OK') : '${e['result']}', tone: e['result'] == 'ok' ? Tone.good : Tone.warn),
                  ],
                ),
              ),
          ];
        },
      );
}

class AdminSystemHealthScreen extends StatelessWidget {
  const AdminSystemHealthScreen({super.key});

  @override
  Widget build(BuildContext context) => LiveList<Json>(
        load: (api) async => asMap(await api.request('/admin/system/health')),
        builder: (context, health, reload) {
          final app = AppScope.of(context);
          final host = asMap(health['host']), services = asMap(health['services']), backup = asMap(health['backup']);
          final bad = [...host.values, ...services.values, backup].map(asMap).where((i) => i['status'] == 'warning' || i['status'] == 'critical').length;
          Widget status(Object? s) => StatusBadge(app.tr(healthStates[s] ?? 'Unknown'), tone: _healthTone(s));
          return [
            Notice(
              bad == 0 ? app.tr('The system works well.') : app.tr('Parts that need attention: {n}', {'n': bad}),
              tone: bad == 0 ? Tone.good : Tone.warn,
              icon: bad == 0 ? Icons.check_circle_rounded : Icons.warning_rounded,
            ),
            SectionTitle(app.tr('Computer')),
            AppCard(
              child: Column(
                children: spaced([
                  for (final MapEntry(:key, value: raw) in host.entries) _usage(context, app, key, asMap(raw), status(asMap(raw)['status'])),
                ], 16),
              ),
            ),
            SectionTitle(app.tr('Services')),
            AppCard(
              child: Column(
                children: spaced([
                  for (final MapEntry(:key, value: raw) in services.entries)
                    Row(children: [Expanded(child: Text(app.tr(healthNames[key] ?? key), style: const TextStyle(fontSize: 15, height: 1.4, fontWeight: FontWeight.w600))), status(asMap(raw)['status'])]),
                ], 12),
              ),
            ),
            SectionTitle(app.tr('Backup')),
            AppCard(
              child: CardHeader(
                icon: Icons.backup_rounded,
                color: _healthTone(backup['status']).color(context),
                title: app.tr('Last backup'),
                subtitle: backup['finished_at'] == null ? app.tr('No backup yet') : app.dateTime(backup['finished_at']),
                trailing: status(backup['status']),
              ),
            ),
          ];
        },
      );

  Widget _usage(BuildContext context, AppState app, String key, Json item, Widget badge) {
    final value = item['value'] as num?;
    final tone = _healthTone(item['status']);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Expanded(child: Text(app.tr(healthNames[key] ?? key), style: const TextStyle(fontSize: 15, height: 1.4, fontWeight: FontWeight.w600))),
            if (value != null) Text(key == 'cpu_temp' ? '${value.round()} °C  ' : '${value.round()} %  ', style: const TextStyle(fontWeight: FontWeight.w700)),
            badge,
          ],
        ),
        if (value != null) ...[
          const SizedBox(height: 8),
          LinearProgressIndicator(value: (value / 100).clamp(0.0, 1.0).toDouble(), minHeight: 8, borderRadius: BorderRadius.circular(4), color: tone.color(context), backgroundColor: Theme.of(context).colorScheme.surfaceContainerHighest),
        ],
      ],
    );
  }
}

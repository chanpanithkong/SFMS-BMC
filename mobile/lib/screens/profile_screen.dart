import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'farm_screen.dart';
import 'login_screen.dart';
import 'more_screen.dart';

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final user = app.user ?? const {};
    final cs = Theme.of(context).colorScheme;
    return RefreshIndicator(
      onRefresh: () => act(context, (_) => app.reloadProfile()),
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
        children: spaced([
          Column(
            children: [
              const Avatar(size: 84),
              const SizedBox(height: 12),
              Text('${user['display_name'] ?? user['username'] ?? ''}', textAlign: TextAlign.center, style: const TextStyle(fontSize: 20, height: 1.4, fontWeight: FontWeight.w700)),
              Muted('@${user['username'] ?? ''}'),
              const SizedBox(height: 8),
              StatusBadge(app.tr(roleNames[user['role']] ?? 'User'), tone: Tone.good, icon: Icons.verified_user_rounded),
            ],
          ),
          AppCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: spaced([
                CardHeader(icon: Icons.translate_rounded, color: cs.primary, title: app.tr('Language')),
                SegmentedButton<String>(
                  showSelectedIcon: false,
                  segments: const [ButtonSegment(value: 'en', label: Text('English')), ButtonSegment(value: 'km', label: Text('ខ្មែរ'))],
                  selected: {app.lang},
                  onSelectionChanged: (s) => app.setLanguage(s.first),
                ),
                CardHeader(icon: Icons.palette_rounded, color: Tone.warn.color(context), title: app.tr('Appearance')),
                SegmentedButton<ThemeMode>(
                  showSelectedIcon: false,
                  segments: [
                    ButtonSegment(value: ThemeMode.system, label: Text(app.tr('Phone'))),
                    ButtonSegment(value: ThemeMode.light, label: Text(app.tr('Light'))),
                    ButtonSegment(value: ThemeMode.dark, label: Text(app.tr('Dark'))),
                  ],
                  selected: {app.themeMode},
                  onSelectionChanged: (s) => app.setTheme(s.first),
                ),
              ]),
            ),
          ),
          const _QuietCard(),
          _ChannelCard(channel: 'telegram', title: app.tr('Telegram alerts'), icon: Icons.send_rounded, open: app.tr('Open Telegram'), prefix: '/start '),
          _ChannelCard(channel: 'facebook', title: app.tr('Facebook Messenger alerts'), icon: Icons.chat_bubble_rounded, open: app.tr('Open Messenger'), prefix: ''),
          AppCard(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: MenuRow(
              icon: Icons.lock_rounded,
              title: app.tr('Change password'),
              onTap: () => showSheet<void>(
                context,
                builder: (sheet) => PasswordForm(
                  onDone: () {
                    Navigator.pop(sheet);
                    showMessage(context, app.tr('Your password is changed.'));
                  },
                ),
              ),
            ),
          ),
        ]),
      ),
    );
  }
}

class _QuietCard extends StatelessWidget {
  const _QuietCard();

  Future<void> _save(BuildContext context, String? start, String? end) async {
    final app = AppScope.read(context);
    await act(context, (api) async {
      await api.request('/me/quiet-hours', method: 'PATCH', body: start == null ? <String, dynamic>{} : {'start': start, 'end': end});
      await app.reloadProfile();
    }, done: app.tr('Saved'));
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final quiet = asMap(app.user?['quiet_hours']);
    final start = '${quiet['start'] ?? ''}', end = '${quiet['end'] ?? ''}';
    Widget time(String label, String value, void Function(String) save) => Expanded(
          child: OutlinedButton(
            style: OutlinedButton.styleFrom(padding: const EdgeInsets.symmetric(vertical: 10)),
            onPressed: () async {
              final picked = await showSheet<String>(context, builder: (_) => _TimeSheet(label, value));
              if (picked != null && picked != value) save(picked);
            },
            child: Column(children: [Muted(label, size: 12), Text(value, style: const TextStyle(fontSize: 22, height: 1.3, fontWeight: FontWeight.w700))]),
          ),
        );
    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: spaced([
          CardHeader(
            icon: Icons.bedtime_rounded,
            color: Tone.info.color(context),
            title: app.tr('Quiet hours'),
            subtitle: app.tr('During quiet hours, only critical alerts reach your Telegram. The others arrive in one message afterwards.'),
            trailing: Switch(value: quiet.isNotEmpty, onChanged: (on) => on ? _save(context, '22:00', '06:00') : _save(context, null, null)),
          ),
          if (quiet.isNotEmpty)
            Row(
              children: [
                time(app.tr('From'), start, (t) => _save(context, t, end)),
                const Padding(padding: EdgeInsets.symmetric(horizontal: 10), child: Icon(Icons.arrow_forward_rounded, size: 20)),
                time(app.tr('Until'), end, (t) => _save(context, start, t)),
              ],
            ),
        ]),
      ),
    );
  }
}

/// Two wheels for hours and minutes, in 24 hours.
class _TimeSheet extends StatefulWidget {
  const _TimeSheet(this.title, this.value);

  final String title;
  final String value;

  @override
  State<_TimeSheet> createState() => _TimeSheetState();
}

class _TimeSheetState extends State<_TimeSheet> {
  late final _parts = widget.value.split(':').map(int.parse).toList();
  late final _hours = FixedExtentScrollController(initialItem: _parts[0]);
  late final _minutes = FixedExtentScrollController(initialItem: _parts[1]);

  @override
  void dispose() {
    _hours.dispose();
    _minutes.dispose();
    super.dispose();
  }

  Widget _wheel(int part, int count, FixedExtentScrollController controller, String label) => Semantics(
        label: label,
        child: SizedBox(
          width: 90,
          height: 170,
          child: ListWheelScrollView.useDelegate(
            controller: controller,
            itemExtent: 52,
            diameterRatio: 1.6,
            physics: const FixedExtentScrollPhysics(),
            onSelectedItemChanged: (i) => setState(() => _parts[part] = i % count),
            childDelegate: ListWheelChildLoopingListDelegate(
              children: [
                for (var i = 0; i < count; i++)
                  Center(
                    child: Text(
                      i.toString().padLeft(2, '0'),
                      style: TextStyle(fontSize: 34, height: 1.2, fontWeight: FontWeight.w800, color: i == _parts[part] ? Theme.of(context).colorScheme.primary : Theme.of(context).colorScheme.onSurfaceVariant.withValues(alpha: 0.4)),
                    ),
                  ),
              ],
            ),
          ),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(widget.title, textAlign: TextAlign.center, style: const TextStyle(fontSize: 20, height: 1.4, fontWeight: FontWeight.w700)),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [_wheel(0, 24, _hours, app.tr('Hour')), const Text(':', style: TextStyle(fontSize: 34, fontWeight: FontWeight.w800)), _wheel(1, 60, _minutes, app.tr('Minute'))],
        ),
        const SizedBox(height: 12),
        FilledButton(onPressed: () => Navigator.pop(context, _parts.map((p) => p.toString().padLeft(2, '0')).join(':')), child: Text(app.tr('Save'))),
      ],
    );
  }
}

class _ChannelCard extends StatefulWidget {
  const _ChannelCard({required this.channel, required this.title, required this.icon, required this.open, required this.prefix});

  final String channel;
  final String title;
  final IconData icon;
  final String open;
  final String prefix;

  @override
  State<_ChannelCard> createState() => _ChannelCardState();
}

class _ChannelCardState extends State<_ChannelCard> {
  Json? _code;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final linked = app.user?['${widget.channel}_linked'] == true;
    final path = '/me/${widget.channel}-link';
    final code = '${widget.prefix}${_code?['code'] ?? ''}';
    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: spaced([
          CardHeader(
            icon: widget.icon,
            color: Tone.info.color(context),
            title: widget.title,
            subtitle: linked ? app.tr('Alerts reach you here.') : app.tr('Get alerts on your phone.'),
            trailing: linked ? StatusBadge(app.tr('Linked'), tone: Tone.good, icon: Icons.check_rounded) : null,
          ),
          if (linked)
            BusyButton(
              label: app.tr('Remove link'),
              danger: true,
              onPressed: () async {
                final ok = await confirmSheet(context, icon: Icons.link_off_rounded, title: app.tr('Remove this link?'), text: app.tr('You will no longer get alerts there.'), action: app.tr('Remove link'), danger: true);
                if (!ok || !context.mounted) return;
                await act(context, (api) async {
                  await api.request(path, method: 'DELETE');
                  await app.reloadProfile();
                });
                if (mounted) setState(() => _code = null);
              },
            )
          else if (_code == null)
            BusyButton(
              label: app.tr('Link now'),
              icon: Icons.add_link_rounded,
              tonal: true,
              onPressed: () => act(context, (api) async {
                final code = asMap(await api.request(path, method: 'POST'));
                if (mounted) setState(() => _code = code);
              }),
            )
          else ...[
            Muted(app.tr('Send this code in the chat. It is valid for 10 minutes.')),
            Row(
              children: [
                Expanded(child: SelectableText(code, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, letterSpacing: 1))),
                IconButton(
                  tooltip: app.tr('Copy'),
                  icon: const Icon(Icons.copy_rounded),
                  onPressed: () {
                    Clipboard.setData(ClipboardData(text: code));
                    showMessage(context, app.tr('Copied'));
                  },
                ),
              ],
            ),
            if (_code!['url'] != null) FilledButton(onPressed: () => launchUrl(Uri.parse('${_code!['url']}'), mode: LaunchMode.externalApplication), child: Text(widget.open)),
            BusyButton(label: app.tr('I have sent it'), tonal: true, onPressed: () => act(context, (_) => app.reloadProfile())),
          ],
        ]),
      ),
    );
  }
}

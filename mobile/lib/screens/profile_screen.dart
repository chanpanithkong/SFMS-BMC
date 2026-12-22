import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/app_state.dart';
import '../widgets/ui_kit.dart';

class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key});

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  Map<String, dynamic>? _tgCode;
  Map<String, dynamic>? _fbCode;
  final _startCtrl = TextEditingController(text: '22:00');
  final _endCtrl = TextEditingController(text: '06:00');
  final _curPassCtrl = TextEditingController();
  final _newPassCtrl = TextEditingController();
  bool _busy = false;
  bool _initQuiet = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!_initQuiet) {
      final q = AppScope.of(context).user?['quiet_hours'] as Map<String, dynamic>?;
      if (q != null) {
        _startCtrl.text = (q['start'] ?? '22:00').toString();
        _endCtrl.text = (q['end'] ?? '06:00').toString();
      }
      _initQuiet = true;
    }
  }

  @override
  void dispose() {
    _startCtrl.dispose();
    _endCtrl.dispose();
    _curPassCtrl.dispose();
    _newPassCtrl.dispose();
    super.dispose();
  }

  Future<void> _linkChannel(String channel) async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      final res = await app.api.request('/me/$channel-link', method: 'POST') as Map<String, dynamic>;
      setState(() {
        if (channel == 'telegram') {
          _tgCode = res;
        } else {
          _fbCode = res;
        }
      });
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _unlinkChannel(String channel) async {
    final app = AppScope.of(context);
    final ok = await showConfirmDialog(context, title: app.tr('Remove link'), message: channel.toUpperCase(), danger: true);
    if (!ok) return;
    setState(() => _busy = true);
    try {
      await app.api.request('/me/$channel-link', method: 'DELETE');
      await app.reloadProfile();
      setState(() {
        if (channel == 'telegram') _tgCode = null;
        if (channel == 'facebook') _fbCode = null;
      });
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _saveQuiet(bool enabled) async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request(
        '/me/quiet-hours',
        method: 'PATCH',
        body: enabled ? {'start': _startCtrl.text.trim(), 'end': _endCtrl.text.trim()} : <String, dynamic>{},
      );
      await app.reloadProfile();
      if (mounted) showApiSnack(context, app.tr('Saved'));
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _changePassword() async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request('/auth/change-password', method: 'POST', body: {
        'current_password': _curPassCtrl.text,
        'new_password': _newPassCtrl.text,
      });
      _curPassCtrl.clear();
      _newPassCtrl.clear();
      if (mounted) showApiSnack(context, app.tr('Saved'));
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _channelCard(AppState app, {required String title, required String channel, required bool linked, required Map<String, dynamic>? codeData, required String linkLabel, required String openLabel, required String copyPrefix}) {
    return SectionCard(
      title: title,
      trailing: StatusBadge(label: linked ? app.tr('Linked') : app.tr('Not linked'), tone: linked ? BadgeTone.emerald : BadgeTone.slate),
      child: linked
          ? OutlinedButton(onPressed: _busy ? null : () => _unlinkChannel(channel), child: Text(app.tr('Remove link')))
          : codeData != null
              ? Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: SelectableText('$copyPrefix${codeData['code']}', style: const TextStyle(fontFamily: 'monospace', fontWeight: FontWeight.w700, fontSize: 15)),
                        ),
                        IconButton(
                          icon: const Icon(Icons.copy, size: 18),
                          onPressed: () {
                            Clipboard.setData(ClipboardData(text: '$copyPrefix${codeData['code']}'));
                            showApiSnack(context, 'Copied');
                          },
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 8,
                      children: [
                        if (codeData['url'] != null)
                          FilledButton(
                            onPressed: () => launchUrl(Uri.parse(codeData['url'].toString()), mode: LaunchMode.externalApplication),
                            child: Text(openLabel),
                          ),
                        OutlinedButton(onPressed: () => app.reloadProfile(), child: Text(app.tr('Refresh'))),
                      ],
                    ),
                  ],
                )
              : FilledButton(onPressed: _busy ? null : () => _linkChannel(channel), child: Text(linkLabel)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final u = app.user ?? {};
    final quiet = u['quiet_hours'] as Map<String, dynamic>?;

    return RefreshIndicator(
      onRefresh: app.reloadProfile,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          SectionCard(
            title: app.tr('Account'),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('${app.tr('Name')}: ${u['display_name'] ?? ''}'),
                Text('${app.tr('Username')}: ${u['username'] ?? ''}'),
                Text('${app.tr('Role')}: ${u['role'] ?? ''}'),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Text('${app.tr('Language')}: '),
                    const SizedBox(width: 8),
                    SegmentedButton<String>(
                      segments: const [
                        ButtonSegment(value: 'en', label: Text('English')),
                        ButtonSegment(value: 'km', label: Text('ខ្មែរ')),
                      ],
                      selected: {app.lang},
                      onSelectionChanged: (s) => app.setLanguage(s.first),
                      showSelectedIcon: false,
                    ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),
          _channelCard(
            app,
            title: app.tr('Telegram alerts'),
            channel: 'telegram',
            linked: u['telegram_linked'] == true,
            codeData: _tgCode,
            linkLabel: app.tr('Link Telegram'),
            openLabel: app.tr('Open Telegram'),
            copyPrefix: '/start ',
          ),
          const SizedBox(height: 14),
          _channelCard(
            app,
            title: app.tr('Facebook Messenger alerts'),
            channel: 'facebook',
            linked: u['facebook_linked'] == true,
            codeData: _fbCode,
            linkLabel: app.tr('Link Facebook Messenger'),
            openLabel: app.tr('Open Messenger'),
            copyPrefix: '',
          ),
          const SizedBox(height: 14),
          SectionCard(
            title: app.tr('Quiet hours'),
            trailing: StatusBadge(
              label: quiet != null ? '${quiet['start']} – ${quiet['end']}' : 'OFF',
              tone: quiet != null ? BadgeTone.emerald : BadgeTone.slate,
            ),
            child: Column(
              children: [
                Row(
                  children: [
                    Expanded(child: TextField(controller: _startCtrl, decoration: const InputDecoration(labelText: 'From (HH:MM)'))),
                    const SizedBox(width: 10),
                    Expanded(child: TextField(controller: _endCtrl, decoration: const InputDecoration(labelText: 'Until (HH:MM)'))),
                  ],
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    FilledButton(onPressed: _busy ? null : () => _saveQuiet(true), child: Text(app.tr('Save'))),
                    const SizedBox(width: 8),
                    if (quiet != null) OutlinedButton(onPressed: _busy ? null : () => _saveQuiet(false), child: Text(app.tr('Turn off'))),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),
          SectionCard(
            title: app.tr('Change password'),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextField(controller: _curPassCtrl, obscureText: true, decoration: InputDecoration(labelText: app.tr('Current password'))),
                const SizedBox(height: 10),
                TextField(controller: _newPassCtrl, obscureText: true, decoration: InputDecoration(labelText: app.tr('New password'))),
                const SizedBox(height: 12),
                FilledButton(onPressed: _busy ? null : _changePassword, child: Text(app.tr('Change password'))),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

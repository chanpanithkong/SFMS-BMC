import 'package:material_ui/material_ui.dart';

import '../core/api_client.dart';
import '../core/app_state.dart';
import '../widgets/ui_kit.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _serverCtrl = TextEditingController();
  final _userCtrl = TextEditingController();
  final _passCtrl = TextEditingController();
  final _otpCtrl = TextEditingController();
  bool _trustCert = true;
  bool _needOtp = false;
  bool _busy = false;
  bool _showServer = false;
  String? _error;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final app = AppScope.of(context);
    if (_serverCtrl.text.isEmpty) {
      _serverCtrl.text = app.serverUrl;
      _trustCert = app.trustSelfSigned;
    }
  }

  @override
  void dispose() {
    _serverCtrl.dispose();
    _userCtrl.dispose();
    _passCtrl.dispose();
    _otpCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final app = AppScope.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await app.updateServer(_serverCtrl.text, _trustCert);
      await app.login(_userCtrl.text.trim(), _passCtrl.text, otp: _needOtp ? _otpCtrl.text.trim() : null);
    } on ApiError catch (e) {
      if (e.code == 'otp_required') {
        setState(() => _needOtp = true);
      }
      setState(() => _error = e.message(app.lang));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final cs = Theme.of(context).colorScheme;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(22),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Row(
                        children: [
                          Container(
                            width: 44,
                            height: 44,
                            decoration: BoxDecoration(
                              color: cs.primary,
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: const Icon(Icons.eco_rounded, color: Colors.white, size: 26),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(app.tr('Smart Home and Farm'), style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                                Text('SHF Mobile', style: Theme.of(context).textTheme.bodySmall?.copyWith(color: cs.onSurface.withValues(alpha: 0.65))),
                              ],
                            ),
                          ),
                          SegmentedButton<String>(
                            segments: const [
                              ButtonSegment(value: 'en', label: Text('EN')),
                              ButtonSegment(value: 'km', label: Text('KM')),
                            ],
                            selected: {app.lang},
                            onSelectionChanged: (s) => app.setLanguage(s.first),
                            showSelectedIcon: false,
                          ),
                        ],
                      ),
                      const SizedBox(height: 20),
                      TextField(
                        controller: _userCtrl,
                        textInputAction: TextInputAction.next,
                        decoration: InputDecoration(labelText: app.tr('Username'), prefixIcon: const Icon(Icons.person_outline)),
                      ),
                      const SizedBox(height: 12),
                      TextField(
                        controller: _passCtrl,
                        obscureText: true,
                        textInputAction: _needOtp ? TextInputAction.next : TextInputAction.done,
                        onSubmitted: (_) => _needOtp ? null : _submit(),
                        decoration: InputDecoration(labelText: app.tr('Password'), prefixIcon: const Icon(Icons.lock_outline)),
                      ),
                      if (_needOtp) ...[
                        const SizedBox(height: 12),
                        TextField(
                          controller: _otpCtrl,
                          keyboardType: TextInputType.number,
                          maxLength: 6,
                          onSubmitted: (_) => _submit(),
                          decoration: InputDecoration(
                            labelText: app.tr('6-digit authenticator code'),
                            prefixIcon: const Icon(Icons.key_outlined),
                            counterText: '',
                          ),
                        ),
                      ],
                      const SizedBox(height: 8),
                      InkWell(
                        borderRadius: BorderRadius.circular(8),
                        onTap: () => setState(() => _showServer = !_showServer),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(vertical: 6),
                          child: Row(
                            children: [
                              Icon(_showServer ? Icons.expand_less : Icons.settings_ethernet, size: 18, color: cs.primary),
                              const SizedBox(width: 6),
                              Expanded(
                                child: Text(
                                  '${app.tr('Server URL')}: ${_serverCtrl.text}',
                                  style: Theme.of(context).textTheme.bodySmall?.copyWith(color: cs.primary),
                                  overflow: TextOverflow.ellipsis,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      if (_showServer) ...[
                        const SizedBox(height: 8),
                        TextField(
                          controller: _serverCtrl,
                          keyboardType: TextInputType.url,
                          decoration: InputDecoration(
                            labelText: app.tr('Server URL'),
                            hintText: 'https://localhost',
                          ),
                        ),
                        const SizedBox(height: 6),
                        Wrap(
                          spacing: 6,
                          children: [
                            ActionChip(
                              label: const Text('https://localhost', style: TextStyle(fontSize: 12)),
                              onPressed: () => setState(() => _serverCtrl.text = 'https://localhost'),
                            ),
                            ActionChip(
                              label: const Text('https://10.0.2.2', style: TextStyle(fontSize: 12)),
                              onPressed: () => setState(() => _serverCtrl.text = 'https://10.0.2.2'),
                            ),
                          ],
                        ),
                        SwitchListTile(
                          contentPadding: EdgeInsets.zero,
                          value: _trustCert,
                          onChanged: (v) => setState(() => _trustCert = v),
                          title: Text(app.tr('Trust local LAN certificate'), style: Theme.of(context).textTheme.bodySmall),
                        ),
                      ],
                      if (_error != null) ...[
                        const SizedBox(height: 10),
                        Container(
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: cs.error.withValues(alpha: 0.1),
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: Text(_error!, style: TextStyle(color: cs.error, fontSize: 13)),
                        ),
                      ],
                      const SizedBox(height: 16),
                      FilledButton(
                        onPressed: _busy ? null : _submit,
                        child: _busy
                            ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                            : Text(app.tr('Sign in')),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class ForcePasswordChangeScreen extends StatefulWidget {
  const ForcePasswordChangeScreen({super.key});

  @override
  State<ForcePasswordChangeScreen> createState() => _ForcePasswordChangeScreenState();
}

class _ForcePasswordChangeScreenState extends State<ForcePasswordChangeScreen> {
  final _curCtrl = TextEditingController();
  final _newCtrl = TextEditingController();
  bool _busy = false;

  @override
  void dispose() {
    _curCtrl.dispose();
    _newCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final app = AppScope.of(context);
    setState(() => _busy = true);
    try {
      await app.api.request('/auth/change-password', method: 'POST', body: {
        'current_password': _curCtrl.text,
        'new_password': _newCtrl.text,
      });
      await app.reloadProfile();
      if (mounted) showApiSnack(context, app.tr('Saved'));
    } catch (e) {
      if (mounted) showApiSnack(context, e, isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Text(app.tr('Change password')),
        actions: [
          TextButton(onPressed: () => app.logout(), child: Text(app.tr('Sign out'))),
        ],
      ),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    TextField(controller: _curCtrl, obscureText: true, decoration: InputDecoration(labelText: app.tr('Current password'))),
                    const SizedBox(height: 12),
                    TextField(controller: _newCtrl, obscureText: true, decoration: InputDecoration(labelText: app.tr('New password'))),
                    const SizedBox(height: 16),
                    FilledButton(onPressed: _busy ? null : _submit, child: Text(app.tr('Change password'))),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

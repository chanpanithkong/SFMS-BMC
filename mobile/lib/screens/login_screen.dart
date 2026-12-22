import 'package:material_ui/material_ui.dart';

import '../core/api_client.dart';
import '../core/app_state.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) => const Scaffold(
        body: DecoratedBox(
          decoration: BoxDecoration(gradient: ShfTheme.hero),
          child: Center(child: Icon(Icons.eco_rounded, size: 88, color: Color(0xFFF2C14E))),
        ),
      );
}

/// A password field with a button that shows what was typed.
class PasswordField extends StatefulWidget {
  const PasswordField({super.key, required this.controller, required this.label, this.onSubmitted, this.hints});

  final TextEditingController controller;
  final String label;
  final VoidCallback? onSubmitted;
  final Iterable<String>? hints;

  @override
  State<PasswordField> createState() => _PasswordFieldState();
}

class _PasswordFieldState extends State<PasswordField> {
  bool _hidden = true;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return TextField(
      controller: widget.controller,
      obscureText: _hidden,
      autofillHints: widget.hints,
      onSubmitted: (_) => widget.onSubmitted?.call(),
      decoration: InputDecoration(
        labelText: widget.label,
        prefixIcon: const Icon(Icons.lock_outline_rounded),
        suffixIcon: IconButton(
          tooltip: _hidden ? app.tr('Show password') : app.tr('Hide password'),
          icon: Icon(_hidden ? Icons.visibility_outlined : Icons.visibility_off_outlined),
          onPressed: () => setState(() => _hidden = !_hidden),
        ),
      ),
    );
  }
}

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _server = TextEditingController();
  final _user = TextEditingController();
  final _password = TextEditingController();
  final _otp = TextEditingController();
  bool _trust = true;
  bool _needOtp = false;
  Object? _error;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_server.text.isEmpty) {
      final app = AppScope.of(context);
      _server.text = app.serverUrl;
      _trust = app.trustSelfSigned;
    }
  }

  @override
  void dispose() {
    for (final c in [_server, _user, _password, _otp]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _submit() async {
    final app = AppScope.read(context);
    setState(() => _error = null);
    try {
      await app.updateServer(_server.text, _trust);
      await app.login(_user.text.trim(), _password.text, otp: _needOtp ? _otp.text.trim() : null);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        // The first time the code is only asked for: that is not a mistake
        final ask = e is ApiError && e.code == 'otp_required' && !_needOtp;
        if (ask) _needOtp = true;
        _error = ask ? null : e;
      });
    }
  }

  Future<void> _serverSheet() async {
    await showSheet<void>(
      context,
      builder: (_) => StatefulBuilder(
        builder: (context, set) {
          final app = AppScope.of(context);
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              CardHeader(icon: Icons.dns_rounded, color: Theme.of(context).colorScheme.primary, title: app.tr('Server address'), subtitle: app.tr('The address of the farm computer. Your admin knows it.')),
              const SizedBox(height: 16),
              TextField(controller: _server, keyboardType: TextInputType.url, autocorrect: false, decoration: InputDecoration(labelText: app.tr('Server URL'), hintText: 'https://192.168.1.10')),
              const SizedBox(height: 8),
              SwitchListTile(contentPadding: EdgeInsets.zero, value: _trust, onChanged: (v) => set(() => _trust = v), title: Text(app.tr('Trust local LAN certificate'), style: const TextStyle(fontSize: 14))),
              const SizedBox(height: 12),
              FilledButton(onPressed: () => Navigator.pop(context), child: Text(app.tr('Done'))),
            ],
          );
        },
      ),
    );
    if (mounted) setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final cs = Theme.of(context).colorScheme;
    return Scaffold(
      body: DecoratedBox(
        decoration: const BoxDecoration(gradient: ShfTheme.hero),
        child: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(20),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: Column(
                  children: [
                    Container(
                      width: 84,
                      height: 84,
                      decoration: BoxDecoration(color: const Color(0x24FFFFFF), borderRadius: BorderRadius.circular(28)),
                      child: const Icon(Icons.eco_rounded, size: 52, color: Color(0xFFF2C14E)),
                    ),
                    const SizedBox(height: 16),
                    Text(app.tr('Smart Home and Farm'), textAlign: TextAlign.center, style: const TextStyle(fontSize: 26, height: 1.4, fontWeight: FontWeight.w800, color: Colors.white)),
                    Text(app.tr('Your home and farm in your pocket'), textAlign: TextAlign.center, style: const TextStyle(fontSize: 14, height: 1.5, color: Color(0xD9FFFFFF))),
                    const SizedBox(height: 24),
                    AppCard(
                      padding: const EdgeInsets.all(20),
                      child: AutofillGroup(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            TextField(
                              controller: _user,
                              autocorrect: false,
                              autofillHints: const [AutofillHints.username],
                              textInputAction: TextInputAction.next,
                              decoration: InputDecoration(labelText: app.tr('Username'), prefixIcon: const Icon(Icons.person_outline_rounded)),
                            ),
                            const SizedBox(height: 12),
                            PasswordField(controller: _password, label: app.tr('Password'), hints: const [AutofillHints.password], onSubmitted: _submit),
                            if (_needOtp) ...[
                              const SizedBox(height: 12),
                              TextField(
                                controller: _otp,
                                autofocus: true,
                                keyboardType: TextInputType.number,
                                autofillHints: const [AutofillHints.oneTimeCode],
                                maxLength: 6,
                                onSubmitted: (_) => _submit(),
                                decoration: InputDecoration(labelText: app.tr('6-digit authenticator code'), prefixIcon: const Icon(Icons.shield_outlined), counterText: ''),
                              ),
                            ],
                            if (_error != null) ...[const SizedBox(height: 12), Notice(messageOf(app, _error!), tone: Tone.bad, icon: Icons.error_outline_rounded)],
                            const SizedBox(height: 18),
                            BusyButton(label: app.tr('Sign in'), onPressed: _submit, expand: true),
                            const SizedBox(height: 6),
                            TextButton.icon(
                              onPressed: _serverSheet,
                              icon: const Icon(Icons.dns_outlined, size: 18),
                              label: Text(_server.text, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 13, color: cs.onSurfaceVariant)),
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: 18),
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        for (final (code, label) in const [('en', 'EN'), ('km', 'KM')])
                          Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 4),
                            child: TextButton(
                              style: TextButton.styleFrom(foregroundColor: Colors.white, backgroundColor: app.lang == code ? const Color(0x33FFFFFF) : null),
                              onPressed: () => app.setLanguage(code),
                              child: Text(label),
                            ),
                          ),
                      ],
                    ),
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

/// Current and new password, for the profile and for the first sign-in.
class PasswordForm extends StatefulWidget {
  const PasswordForm({super.key, this.onDone});

  final VoidCallback? onDone;

  @override
  State<PasswordForm> createState() => _PasswordFormState();
}

class _PasswordFormState extends State<PasswordForm> {
  final _current = TextEditingController();
  final _next = TextEditingController();
  Object? _error;

  @override
  void dispose() {
    _current.dispose();
    _next.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() => _error = null);
    try {
      await AppScope.read(context).changePassword(_current.text, _next.text);
      widget.onDone?.call();
    } catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final wrong = _error is ApiError && (_error as ApiError).code == 'invalid_credentials';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        CardHeader(icon: Icons.lock_rounded, color: Theme.of(context).colorScheme.primary, title: app.tr('Change password'), subtitle: app.tr('Use at least 12 characters.')),
        const SizedBox(height: 16),
        PasswordField(controller: _current, label: app.tr('Current password'), hints: const [AutofillHints.password]),
        const SizedBox(height: 12),
        PasswordField(controller: _next, label: app.tr('New password'), hints: const [AutofillHints.newPassword], onSubmitted: _save),
        if (_error != null) ...[
          const SizedBox(height: 12),
          Notice(wrong ? app.tr('The current password is wrong.') : messageOf(app, _error!), tone: Tone.bad, icon: Icons.error_outline_rounded),
        ],
        const SizedBox(height: 18),
        BusyButton(label: app.tr('Change password'), onPressed: _save, expand: true),
      ],
    );
  }
}

class ForcePasswordChangeScreen extends StatelessWidget {
  const ForcePasswordChangeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(app.tr('Welcome')), actions: [TextButton(onPressed: app.logout, child: Text(app.tr('Sign out')))]),
      body: SafeArea(
        child: Align(
          alignment: Alignment.topCenter,
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(16),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Column(
                children: [
                  Notice(app.tr('Choose your own password before you continue.'), tone: Tone.info, icon: Icons.info_outline_rounded),
                  const SizedBox(height: 14),
                  const AppCard(child: PasswordForm()),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

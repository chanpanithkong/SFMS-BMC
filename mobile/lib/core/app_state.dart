import 'dart:async';
import 'dart:convert';

import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import 'api_client.dart';
import 'http_transport.dart';
import 'i18n.dart';

class AppState extends ChangeNotifier {
  static const _kServerUrl = 'shf_server_url';
  static const _kTrustCert = 'shf_trust_cert';
  static const _kRefreshCookie = 'shf_refresh_cookie';
  static const _kTheme = 'shf_theme_mode';
  static const _kLang = 'shf_lang';

  String serverUrl = 'https://localhost';
  bool trustSelfSigned = true;
  ThemeMode themeMode = ThemeMode.system;
  String lang = 'en';

  bool initialized = false;
  Map<String, dynamic>? user;
  bool wsConnected = false;

  late ShfApiClient api;

  final _eventsController = StreamController<Map<String, dynamic>>.broadcast();
  Stream<Map<String, dynamic>> get events => _eventsController.stream;

  WebSocketChannel? _ws;
  Timer? _wsReconnect;
  bool _disposed = false;

  AppState() {
    api = ShfApiClient(
      baseUrl: serverUrl,
      trustSelfSigned: trustSelfSigned,
      onRefreshCookieChanged: _saveRefreshCookie,
      onSessionExpired: _handleSessionExpired,
    );
  }

  bool get isAuthenticated => user != null;
  bool get mustChangePassword => user?['must_change_password'] == true;

  bool can(String capability) {
    final caps = user?['capabilities'];
    if (caps is List) return caps.contains(capability);
    return false;
  }

  String tr(String text) => AppI18n.tr(lang, text);
  String pick(Map<String, dynamic>? item, {String fallback = ''}) => AppI18n.pick(lang, item, fallback: fallback);

  Future<void> init() async {
    final prefs = await SharedPreferences.getInstance();
    serverUrl = prefs.getString(_kServerUrl) ?? serverUrl;
    trustSelfSigned = prefs.getBool(_kTrustCert) ?? true;
    lang = prefs.getString(_kLang) ?? 'en';
    final t = prefs.getString(_kTheme);
    themeMode = t == 'dark' ? ThemeMode.dark : (t == 'light' ? ThemeMode.light : ThemeMode.system);

    final cookie = prefs.getString(_kRefreshCookie);
    api.configure(baseUrl: serverUrl, trustSelfSigned: trustSelfSigned);
    api.refreshCookie = cookie;

    if (cookie != null && cookie.isNotEmpty) {
      final ok = await api.refreshSession();
      if (ok) {
        try {
          user = await api.request('/me') as Map<String, dynamic>;
          lang = (user?['preferred_lang'] ?? lang).toString();
          _connectWs();
        } catch (_) {
          user = null;
        }
      }
    }
    initialized = true;
    notifyListeners();
  }

  Future<void> _saveRefreshCookie(String? cookie) async {
    final prefs = await SharedPreferences.getInstance();
    if (cookie == null || cookie.isEmpty) {
      await prefs.remove(_kRefreshCookie);
    } else {
      await prefs.setString(_kRefreshCookie, cookie);
    }
  }

  void _handleSessionExpired() {
    user = null;
    _disconnectWs();
    notifyListeners();
  }

  Future<void> updateServer(String url, bool trust) async {
    serverUrl = url.trim().replaceAll(RegExp(r'/+$'), '');
    trustSelfSigned = trust;
    api.configure(baseUrl: serverUrl, trustSelfSigned: trustSelfSigned);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kServerUrl, serverUrl);
    await prefs.setBool(_kTrustCert, trustSelfSigned);
    notifyListeners();
  }

  Future<void> login(String username, String password, {String? otp}) async {
    final data = await api.login(username, password, otp: otp);
    user = data['user'] as Map<String, dynamic>;
    lang = (user?['preferred_lang'] ?? lang).toString();
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kLang, lang);
    _connectWs();
    notifyListeners();
  }

  Future<void> reloadProfile() async {
    if (!isAuthenticated) return;
    user = await api.request('/me') as Map<String, dynamic>;
    notifyListeners();
  }

  Future<void> setLanguage(String newLang) async {
    lang = newLang;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kLang, lang);
    notifyListeners();
    if (isAuthenticated) {
      try {
        user = await api.request('/me', method: 'PATCH', body: {'preferred_lang': newLang}) as Map<String, dynamic>;
        notifyListeners();
      } catch (_) {}
    }
  }

  Future<void> toggleTheme() async {
    themeMode = themeMode == ThemeMode.dark ? ThemeMode.light : ThemeMode.dark;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kTheme, themeMode == ThemeMode.dark ? 'dark' : 'light');
    notifyListeners();
  }

  Future<void> logout() async {
    _disconnectWs();
    await api.logout();
    user = null;
    notifyListeners();
  }

  Future<void> _connectWs() async {
    _disconnectWs();
    if (!isAuthenticated || _disposed) return;
    try {
      final ticket = await api.wsTicket();
      final wsBase = serverUrl.replaceFirst(RegExp(r'^https://'), 'wss://').replaceFirst(RegExp(r'^http://'), 'ws://');
      final uri = Uri.parse('$wsBase/ws?ticket=$ticket');
      _ws = await connectWebSocket(
        uri,
        origin: serverUrl,
        trustSelfSigned: trustSelfSigned,
      );
      wsConnected = true;
      notifyListeners();
      _ws!.stream.listen(
        (raw) {
          try {
            final msg = jsonDecode(raw.toString());
            if (msg is Map<String, dynamic> && msg['event'] != 'ping') {
              _eventsController.add(msg);
            }
          } catch (_) {}
        },
        onDone: _scheduleReconnect,
        onError: (_) => _scheduleReconnect(),
        cancelOnError: true,
      );
    } catch (_) {
      _scheduleReconnect();
    }
  }

  void _scheduleReconnect() {
    wsConnected = false;
    if (!_disposed) notifyListeners();
    _wsReconnect?.cancel();
    if (isAuthenticated && !_disposed) {
      _wsReconnect = Timer(const Duration(seconds: 4), _connectWs);
    }
  }

  void _disconnectWs() {
    _wsReconnect?.cancel();
    _wsReconnect = null;
    _ws?.sink.close();
    _ws = null;
    wsConnected = false;
  }

  @override
  void dispose() {
    _disposed = true;
    _disconnectWs();
    _eventsController.close();
    api.dispose();
    super.dispose();
  }
}

class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState state, required super.child}) : super(notifier: state);

  static AppState of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<AppScope>();
    assert(scope != null, 'AppScope not found in widget tree');
    return scope!.notifier!;
  }
}

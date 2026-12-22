import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import 'http_transport.dart';

class ApiError implements Exception {
  final String code;
  final String messageEn;
  final String messageKm;
  final int status;
  final Map<String, dynamic>? details;

  ApiError({
    required this.code,
    required this.messageEn,
    required this.messageKm,
    this.status = 0,
    this.details,
  });

  String message(String lang) => lang == 'km' ? messageKm : messageEn;

  @override
  String toString() => 'ApiError($status, $code): $messageEn';
}

/// REST API client matching frontend-web/src/lib/api.ts.
/// Supports Bearer access tokens, HttpOnly refresh cookie rotation, and local LAN self-signed certs.
class ShfApiClient {
  String baseUrl;
  bool trustSelfSigned;
  String? accessToken;
  String? refreshCookie;
  final Future<void> Function(String? cookie)? onRefreshCookieChanged;
  final void Function()? onSessionExpired;

  late http.Client _client;
  Future<bool>? _refreshing;

  ShfApiClient({
    required this.baseUrl,
    this.trustSelfSigned = true,
    this.accessToken,
    this.refreshCookie,
    this.onRefreshCookieChanged,
    this.onSessionExpired,
  }) {
    _rebuildClient();
  }

  void _rebuildClient() {
    _client = createHttpClient(trustSelfSigned: trustSelfSigned);
  }

  void configure({required String baseUrl, required bool trustSelfSigned}) {
    this.baseUrl = baseUrl.trim().replaceAll(RegExp(r'/+$'), '');
    this.trustSelfSigned = trustSelfSigned;
    _client.close();
    _rebuildClient();
  }

  Uri _uri(String path) => Uri.parse('$baseUrl/api$path');

  Map<String, String> _headers({bool jsonBody = false, bool includeCookie = false}) {
    final h = <String, String>{};
    if (jsonBody) h['Content-Type'] = 'application/json';
    if (accessToken != null && accessToken!.isNotEmpty) {
      h['Authorization'] = 'Bearer $accessToken';
    }
    if (includeCookie && refreshCookie != null && refreshCookie!.isNotEmpty) {
      h['Cookie'] = 'shf_refresh=$refreshCookie';
    }
    return h;
  }

  void _captureRefreshCookie(http.Response res) {
    final setCookie = res.headers['set-cookie'];
    if (setCookie == null) return;
    final match = RegExp(r'shf_refresh=([^;]+)').firstMatch(setCookie);
    if (match != null) {
      final val = match.group(1);
      refreshCookie = (val == null || val.isEmpty) ? null : val;
      onRefreshCookieChanged?.call(refreshCookie);
    }
  }

  ApiError _parseError(http.Response res) {
    try {
      final decoded = jsonDecode(res.body);
      if (decoded is Map<String, dynamic> && decoded['code'] != null) {
        return ApiError(
          code: decoded['code'].toString(),
          messageEn: (decoded['message_en'] ?? 'Request failed.').toString(),
          messageKm: (decoded['message_km'] ?? 'សំណើបរាជ័យ។').toString(),
          status: res.statusCode,
          details: decoded['details'] is Map<String, dynamic> ? decoded['details'] as Map<String, dynamic> : null,
        );
      }
    } catch (_) {}
    return ApiError(
      code: 'internal_error',
      messageEn: 'Server returned HTTP ${res.statusCode}.',
      messageKm: 'ម៉ាស៊ីនបម្រើឆ្លើយតប HTTP ${res.statusCode}។',
      status: res.statusCode,
    );
  }

  Future<http.Response> _raw(String method, String path, {Object? body, bool includeCookie = false}) async {
    final uri = _uri(path);
    final headers = _headers(jsonBody: body != null, includeCookie: includeCookie);
    final encoded = body == null ? null : jsonEncode(body);
    try {
      switch (method) {
        case 'GET':
          return await _client.get(uri, headers: headers).timeout(const Duration(seconds: 15));
        case 'POST':
          return await _client.post(uri, headers: headers, body: encoded).timeout(const Duration(seconds: 15));
        case 'PATCH':
          return await _client.patch(uri, headers: headers, body: encoded).timeout(const Duration(seconds: 15));
        case 'DELETE':
          return await _client.delete(uri, headers: headers, body: encoded).timeout(const Duration(seconds: 15));
        default:
          throw UnsupportedError('HTTP method $method');
      }
    } catch (e) {
      throw ApiError(
        code: 'offline',
        messageEn: 'No connection to the server. Check the Wi-Fi and the server address.',
        messageKm: 'គ្មានការតភ្ជាប់ទៅម៉ាស៊ីនបម្រើទេ។ សូមពិនិត្យ Wi-Fi និងអាសយដ្ឋានម៉ាស៊ីនបម្រើ។',
      );
    }
  }

  Future<Map<String, dynamic>> login(String username, String password, {String? otp}) async {
    final payload = <String, dynamic>{'username': username, 'password': password};
    if (otp != null && otp.isNotEmpty) payload['otp'] = otp;
    final res = await _raw('POST', '/auth/login', body: payload);
    if (res.statusCode < 200 || res.statusCode >= 300) throw _parseError(res);
    _captureRefreshCookie(res);
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    accessToken = data['access_token'] as String?;
    return data;
  }

  Future<bool> refreshSession() async {
    if (refreshCookie == null || refreshCookie!.isEmpty) return false;
    _refreshing ??= _doRefresh().whenComplete(() => _refreshing = null);
    return _refreshing!;
  }

  Future<bool> _doRefresh() async {
    try {
      final res = await _raw('POST', '/auth/refresh', includeCookie: true);
      if (res.statusCode < 200 || res.statusCode >= 300) {
        accessToken = null;
        refreshCookie = null;
        await onRefreshCookieChanged?.call(null);
        return false;
      }
      _captureRefreshCookie(res);
      final data = jsonDecode(res.body) as Map<String, dynamic>;
      accessToken = data['access_token'] as String?;
      return accessToken != null;
    } catch (_) {
      return false;
    }
  }

  Future<void> logout() async {
    try {
      await _raw('POST', '/auth/logout');
    } catch (_) {}
    accessToken = null;
    refreshCookie = null;
    await onRefreshCookieChanged?.call(null);
  }

  Future<Map<String, dynamic>> changePassword(String current, String next) async {
    final res = await _signedIn('POST', '/auth/change-password', body: {'current_password': current, 'new_password': next});
    _captureRefreshCookie(res);
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    accessToken = data['access_token'] as String?;
    return data;
  }

  Future<dynamic> request(String path, {String method = 'GET', Object? body}) async {
    final res = await _signedIn(method, path, body: body);
    if (res.statusCode == 204 || res.body.isEmpty) return null;
    return jsonDecode(res.body);
  }

  Future<http.Response> _signedIn(String method, String path, {Object? body}) async {
    var res = await _raw(method, path, body: body);
    if (res.statusCode == 401) {
      final err = _parseError(res);
      if (err.code != 'unauthenticated') throw err;
      final ok = await refreshSession();
      if (!ok) {
        onSessionExpired?.call();
        throw err;
      }
      res = await _raw(method, path, body: body);
    }
    if (res.statusCode < 200 || res.statusCode >= 300) throw _parseError(res);
    return res;
  }

  Future<Uint8List> getBytes(String path) async {
    var res = await _raw('GET', path);
    if (res.statusCode == 401 && await refreshSession()) {
      res = await _raw('GET', path);
    }
    if (res.statusCode < 200 || res.statusCode >= 300) throw _parseError(res);
    return res.bodyBytes;
  }

  Future<String> wsTicket() async {
    final data = await request('/auth/ws-ticket', method: 'POST') as Map<String, dynamic>;
    return data['ticket'] as String;
  }

  void dispose() {
    _client.close();
  }
}

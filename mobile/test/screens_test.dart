import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shf_mobile/core/api_client.dart';
import 'package:shf_mobile/core/app_state.dart';
import 'package:shf_mobile/core/format.dart';
import 'package:shf_mobile/core/theme.dart';
import 'package:shf_mobile/screens/admin_screens.dart';
import 'package:shf_mobile/screens/alerts_screen.dart';
import 'package:shf_mobile/screens/cameras_screen.dart';
import 'package:shf_mobile/screens/dashboard_screen.dart';
import 'package:shf_mobile/screens/farm_screen.dart';
import 'package:shf_mobile/screens/login_screen.dart';
import 'package:shf_mobile/screens/more_screen.dart';
import 'package:shf_mobile/screens/profile_screen.dart';
import 'package:shf_mobile/screens/schedules_screen.dart';

/// Answers from a file, and remembers what was sent.
class FakeApi extends ShfApiClient {
  FakeApi(this.answers) : super(baseUrl: 'https://test');

  final Json answers;
  final sent = <String>[];
  bool offline = false;

  @override
  Future<dynamic> request(String path, {String method = 'GET', Object? body}) async {
    if (offline) throw ApiError(code: 'offline', messageEn: 'No connection', messageKm: 'គ្មានការតភ្ជាប់');
    if (method == 'GET') return jsonDecode(jsonEncode(answers[path]));
    sent.add('$method $path ${jsonEncode(body)}');
    return path.endsWith('/confirm') ? {'token': 'T'} : <String, dynamic>{};
  }
}

Json answers() {
  final data = jsonDecode(File('test/fixtures/api.json').readAsStringSync()) as Json;
  // States that the fixture does not have: everything wrong at the same time
  final zones = asList(data['/zones']);
  Json zone(String type) => zones.firstWhere((z) => z['type'] == type);
  final house = asList(zone('house')['outputs']);
  house.first.addAll({'on': true, 'remaining_sec': 5000, 'source': 'button'});
  final strong = house.firstWhere((o) => o['safety_class'] == 'high_power');
  strong.addAll({'on': false, 'online': true, 'maintenance': false, 'max_runtime_sec': 3600});
  final coop = asMap(zone('poultry')['poultry']);
  asMap(asMap(coop['node'])['state'])['failsafes'] = ['hot', 'air_hot'];
  coop['flock_day'] = 12;
  final hydro = asMap(asMap(zone('hydroponic')['hydro'])['node']);
  hydro['online'] = false;
  asMap(hydro['state']).addAll({'tank': 'low', 'flow_fault': true, 'maintenance_sec': 600, 'supply': {'mains': false}, 'circulation': {'on': false, 'state': 'paused', 'remaining_sec': 300}});
  final garden = asMap(zone('irrigation')['irrigation']);
  asMap(garden['status']).addAll({'leak': true, 'tank': 'low', 'pump': true, 'rain_hold_sec': 9000});
  asList(garden['beds']).first.addAll({'state': 'watering', 'remaining_sec': 300, 'next': ['2026-12-23T23:00:00Z']});
  data['/cameras'] = [
    {'id': 'c1', 'name_en': 'Gate', 'name_km': 'ខ្លោងទ្វារ', 'zone': {'name_en': 'House 1', 'name_km': 'ផ្ទះ 1'}, 'online': false, 'reason': 'unreachable', 'photo_ts': null},
  ];
  return data;
}

Future<FakeApi> open(WidgetTester tester, Widget screen, {String lang = 'en', bool dark = false, double width = 320, double text = 1.3, bool offline = false, Json? data}) async {
  tester.view.physicalSize = Size(width, 4000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final app = AppState();
  final api = FakeApi(data ?? answers())..offline = offline;
  app
    ..api = api
    ..lang = lang
    ..user = {
      'username': 'tester',
      'display_name': 'A person with a rather long name',
      'role': 'admin',
      'quiet_hours': {'start': '22:00', 'end': '06:00'},
      'telegram_linked': true,
      'capabilities': ['admin', 'alerts.ack', 'circulation', 'control', 'dose', 'maintenance', 'schedules', 'schedules.high_power'],
    };
  await tester.pumpWidget(AppScope(
    state: app,
    child: MaterialApp(
      theme: dark ? ShfTheme.dark() : ShfTheme.light(),
      builder: (context, child) => MediaQuery(data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(text), disableAnimations: true), child: child!),
      home: screen is LoginScreen ? screen : Scaffold(body: screen),
    ),
  ));
  await tester.pump();
  await tester.pump(const Duration(seconds: 1));
  addTearDown(() async => tester.pumpWidget(const SizedBox()));
  return api;
}

void main() {
  setUpAll(() async {
    for (final family in ['Geist', 'NotoSansKhmer']) {
      final loader = FontLoader(family);
      for (final f in Directory('assets/fonts').listSync().whereType<File>().where((f) => f.path.contains('$family-') && f.path.endsWith('.ttf'))) {
        loader.addFont(Future.value(ByteData.sublistView(f.readAsBytesSync())));
      }
      await loader.load();
    }
  });

  final screens = <String, Widget Function()>{
    'login': () => const LoginScreen(),
    'home': () => DashboardScreen(onAlerts: () {}, onPlace: (_) {}),
    for (final p in Place.values) p.type: () => FarmScreen(place: p, onPlace: (_) {}),
    'alerts': () => const AlertsScreen(),
    'cameras': () => const CamerasScreen(),
    'schedules': () => const SchedulesScreen(),
    'more': () => const MoreScreen(),
    'profile': () => const ProfileScreen(),
    'devices': () => const AdminDevicesScreen(),
    'zones': () => const AdminZonesScreen(),
    'admin cameras': () => const AdminCamerasScreen(),
    'rules': () => const AdminAlertRulesScreen(),
    'users': () => const AdminUsersScreen(),
    'audit log': () => const AdminAuditLogScreen(),
    'health': () => const AdminSystemHealthScreen(),
  };
  for (final MapEntry(key: name, value: build) in screens.entries) {
    testWidgets('$name fits on a 320 px phone with large text', (tester) async {
      for (final lang in ['en', 'km']) {
        await open(tester, build(), lang: lang, dark: lang == 'km');
        expect(tester.takeException(), isNull, reason: lang);
        expect(find.text('Could not load this page'), findsNothing);
      }
    });
  }

  testWidgets('a page that cannot load says so and tries again', (tester) async {
    final api = await open(tester, const AlertsScreen(), offline: true);
    expect(find.text('Could not load this page'), findsOneWidget);
    api.offline = false;
    await tester.tap(find.text('Try again'));
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('Could not load this page'), findsNothing);
  });

  testWidgets('a strong appliance asks first, then sends the token and the time', (tester) async {
    final data = answers();
    final strong = asList(asList(data['/zones']).firstWhere((z) => z['type'] == 'house')['outputs']).firstWhere((o) => o['safety_class'] == 'high_power');
    final api = await open(tester, FarmScreen(place: Place.house, onPlace: (_) {}), data: data);
    await tester.tap(find.text('${strong['name_en']}'));
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    expect(api.sent, isEmpty);
    await tester.tap(find.text('10 min'));
    await tester.pump();
    await tester.tap(find.text('Turn on'));
    await tester.pump(const Duration(seconds: 1));
    expect(api.sent, ['POST /devices/${strong['id']}/confirm null', 'POST /devices/${strong['id']}/commands {"action":"on","duration_sec":600,"token":"T"}']);
  });

  testWidgets('watering sends the time to the right address', (tester) async {
    final data = answers();
    final garden = asMap(asList(data['/zones']).firstWhere((z) => z['type'] == 'irrigation')['irrigation']);
    final bed = asList(garden['beds'])[1];
    final api = await open(tester, FarmScreen(place: Place.irrigation, onPlace: (_) {}), data: data);
    await tester.tap(find.text('Water now').first);
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    await tester.tap(find.text('5 min'));
    await tester.pump();
    await tester.tap(find.text('Water now').last);
    await tester.pump(const Duration(seconds: 1));
    expect(api.sent, ['POST /irrigation/zones/${garden['id']}/beds/${bed['id']}/run {"duration_sec":300}']);
  });
}

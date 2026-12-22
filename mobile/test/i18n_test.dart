import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:shf_mobile/core/i18n.dart';
import 'package:shf_mobile/core/labels.dart';
import 'package:shf_mobile/core/theme.dart';

void main() {
  test('every text of the app has a Khmer text with the same values', () {
    final texts = <String>{
      for (final map in [roleNames, severityNames, nodeTypes, circulationStates, bedStates, bedModes, sources, failsafes, actions, liquids, cameraReasons, healthNames, healthStates, eventGroups]) ...map.values,
      ...days,
      for (final p in Place.values) p.label,
    };
    final call = RegExp(r"\btr\('([^']+)'");
    final other = RegExp(r"\b(?:row|metric)\([^']*(?:'[a-z_]+', )?'([^']+)'");
    for (final file in Directory('lib').listSync(recursive: true).whereType<File>().where((f) => f.path.endsWith('.dart'))) {
      final source = file.readAsStringSync();
      texts.addAll(call.allMatches(source).map((m) => m[1]!));
      texts.addAll(other.allMatches(source).map((m) => m[1]!));
    }
    expect(texts.length, greaterThan(250));
    expect([for (final t in texts) if (t.contains(RegExp('[A-Za-z]')) && !AppI18n.km.containsKey(t)) t], isEmpty);
    final value = RegExp(r'\{\w+\}');
    for (final MapEntry(:key, value: khmer) in AppI18n.km.entries) {
      expect(value.allMatches(khmer).map((m) => m[0]).toSet(), value.allMatches(key).map((m) => m[0]).toSet(), reason: key);
    }
  });

  test('values are put into the text', () {
    expect(AppI18n.tr('en', '{n} min ago', {'n': 5}), '5 min ago');
    expect(AppI18n.tr('km', '{n} min ago', {'n': 5}), '5 នាទីមុន');
  });
}

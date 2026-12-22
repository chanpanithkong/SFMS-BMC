import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:shf_mobile/core/i18n.dart';
import 'package:shf_mobile/main.dart';

void main() {
  testWidgets('SHF Mobile renders login screen with EN/KM switcher', (WidgetTester tester) async {
    SharedPreferences.setMockInitialValues({});
    await tester.pumpWidget(const ShfMobileApp());
    await tester.pumpAndSettle();

    expect(find.text('Smart Home and Farm'), findsOneWidget);
    expect(find.text('Sign in'), findsOneWidget);

    await tester.tap(find.text('KM'));
    await tester.pumpAndSettle();
    expect(find.text(AppI18n.tr('km', 'Sign in')), findsOneWidget);
  });

  test('AppI18n pick selects English or Khmer with fallback', () {
    final zone = {'name_en': 'Tank 1', 'name_km': 'ធុង 1'};
    expect(AppI18n.pick('en', zone), 'Tank 1');
    expect(AppI18n.pick('km', zone), 'ធុង 1');
    expect(AppI18n.pick('km', {'name_en': 'Only EN'}), 'Only EN');
  });
}

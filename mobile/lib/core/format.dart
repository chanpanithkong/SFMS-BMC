import 'app_state.dart';

const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const _monthsKm = ['មករា', 'កុម្ភៈ', 'មីនា', 'មេសា', 'ឧសភា', 'មិថុនា', 'កក្កដា', 'សីហា', 'កញ្ញា', 'តុលា', 'វិច្ឆិកា', 'ធ្នូ'];

/// Times in Phnom Penh time and 24 hours in both languages, as on the web (FR-I18N-08).
extension Format on AppState {
  static DateTime? _farm(Object? ts) => DateTime.tryParse('${ts ?? ''}')?.toUtc().add(const Duration(hours: 7));

  static DateTime farmNow() => DateTime.now().toUtc().add(const Duration(hours: 7));

  static String _two(int n) => n.toString().padLeft(2, '0');

  String time(Object? ts) {
    final t = _farm(ts);
    return t == null ? '–' : '${_two(t.hour)}:${_two(t.minute)}';
  }

  String day(DateTime t) => '${t.day} ${(lang == 'km' ? _monthsKm : _months)[t.month - 1]}';

  String dateTime(Object? ts) {
    final t = _farm(ts);
    return t == null ? '–' : '${day(t)}, ${time(ts)}';
  }

  /// "5 min ago" for the last hours, then the date.
  String ago(Object? ts) {
    final t = _farm(ts);
    if (t == null) return '–';
    final minutes = farmNow().difference(t).inMinutes;
    if (minutes < 1) return tr('Just now');
    if (minutes < 60) return tr('{n} min ago', {'n': minutes});
    if (minutes < 24 * 60) return tr('{n} h ago', {'n': minutes ~/ 60});
    return dateTime(ts);
  }

  /// 95 → 1:35, 3700 → 1:01:40
  String clock(int sec) {
    final h = sec ~/ 3600, m = sec % 3600 ~/ 60, s = sec % 60;
    return h > 0 ? '$h:${_two(m)}:${_two(s)}' : '$m:${_two(s)}';
  }
}

typedef Json = Map<String, dynamic>;

Json asMap(Object? value) => value is Json ? value : const {};
List<Json> asList(Object? value) => value is List ? value.whereType<Json>().toList() : const [];

/// One measured value of a node: null when the node never sent it.
({double value, bool fault})? reading(Json node, String key) {
  final r = asMap(asMap(node['readings'])[key]);
  final value = r['value'];
  if (r['quality'] == 'fault') return (value: 0, fault: true);
  return value is num ? (value: value.toDouble(), fault: false) : null;
}

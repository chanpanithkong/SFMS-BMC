import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../core/api_client.dart';
import '../core/app_state.dart';
import '../core/format.dart';
import '../core/theme.dart';

/// White rounded surface with a soft shadow. With [onTap] the whole card is a button.
class AppCard extends StatelessWidget {
  const AppCard({super.key, required this.child, this.onTap, this.padding = const EdgeInsets.all(16), this.gradient, this.border});

  final Widget child;
  final VoidCallback? onTap;
  final EdgeInsetsGeometry padding;
  final Gradient? gradient;
  final Color? border;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final dark = cs.brightness == Brightness.dark;
    final radius = BorderRadius.circular(24);
    return AnimatedContainer(
      duration: const Duration(milliseconds: 250),
      decoration: BoxDecoration(
        color: gradient == null ? cs.surface : null,
        gradient: gradient,
        borderRadius: radius,
        border: Border.all(color: border ?? (dark ? cs.outlineVariant : Colors.transparent)),
        boxShadow: dark ? null : const [BoxShadow(color: Color(0x12063D35), blurRadius: 20, offset: Offset(0, 6))],
      ),
      child: Material(
        type: MaterialType.transparency,
        borderRadius: radius,
        clipBehavior: Clip.antiAlias,
        child: InkWell(onTap: onTap, child: Padding(padding: padding, child: child)),
      ),
    );
  }
}

class IconBubble extends StatelessWidget {
  const IconBubble(this.icon, {super.key, required this.color, this.size = 44});

  final IconData icon;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(color: color.withValues(alpha: 0.14), borderRadius: BorderRadius.circular(size * 0.34)),
        child: Icon(icon, color: color, size: size * 0.54),
      );
}

class StatusBadge extends StatelessWidget {
  const StatusBadge(this.label, {super.key, this.tone = Tone.neutral, this.icon});

  final String label;
  final Tone tone;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final color = tone.color(context);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.13), borderRadius: BorderRadius.circular(20)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[Icon(icon, size: 14, color: color), const SizedBox(width: 5)],
          Flexible(child: Text(label, style: TextStyle(fontSize: 12, height: 1.35, fontWeight: FontWeight.w600, color: color))),
        ],
      ),
    );
  }
}

class OnlineBadge extends StatelessWidget {
  const OnlineBadge(this.online, {super.key});

  final bool online;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return StatusBadge(online ? app.tr('Online') : app.tr('Offline'), tone: online ? Tone.good : Tone.bad, icon: online ? Icons.wifi_rounded : Icons.wifi_off_rounded);
  }
}

/// Icon, title and a trailing widget at the top of a card.
class CardHeader extends StatelessWidget {
  const CardHeader({super.key, required this.icon, required this.color, required this.title, this.subtitle, this.trailing});

  final IconData icon;
  final Color color;
  final String title;
  final String? subtitle;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Row(
        children: [
          IconBubble(icon, color: color),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: const TextStyle(fontSize: 17, height: 1.35, fontWeight: FontWeight.w700)),
                if (subtitle != null) Muted(subtitle!),
              ],
            ),
          ),
          if (trailing != null) ...[const SizedBox(width: 8), trailing!],
        ],
      );
}

class Muted extends StatelessWidget {
  const Muted(this.text, {super.key, this.size = 13});

  final String text;
  final double size;

  @override
  Widget build(BuildContext context) => Text(text, style: TextStyle(fontSize: size, height: 1.45, color: Theme.of(context).colorScheme.onSurfaceVariant));
}

class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key, this.action, this.onAction});

  final String text;
  final String? action;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(left: 4, top: 8),
        child: Row(
          children: [
            Expanded(child: Text(text, style: const TextStyle(fontSize: 18, height: 1.4, fontWeight: FontWeight.w700))),
            if (action != null) TextButton(onPressed: onAction, child: Text(action!)) else const SizedBox(height: 36),
          ],
        ),
      );
}

/// A coloured note with an icon, for things that need attention.
class Notice extends StatelessWidget {
  const Notice(this.text, {super.key, this.tone = Tone.warn, this.icon = Icons.warning_amber_rounded});

  final String text;
  final Tone tone;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final color = tone.color(context);
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.1), borderRadius: BorderRadius.circular(16)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 20, color: color),
          const SizedBox(width: 10),
          Expanded(child: Text(text, style: TextStyle(fontSize: 14, height: 1.45, fontWeight: FontWeight.w500, color: color))),
        ],
      ),
    );
  }
}

/// A small box with one value.
class Metric extends StatelessWidget {
  const Metric({super.key, required this.icon, required this.label, required this.value, required this.color});

  final IconData icon;
  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: Theme.of(context).colorScheme.surfaceContainerHighest.withValues(alpha: 0.7), borderRadius: BorderRadius.circular(18)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icon, size: 20, color: color),
            const SizedBox(height: 6),
            Text(value, style: const TextStyle(fontSize: 18, height: 1.3, fontWeight: FontWeight.w700)),
            Muted(label, size: 12),
          ],
        ),
      );
}

/// A value on a scale, with the good range marked, so that people see at once whether it is right.
class RangeBar extends StatelessWidget {
  const RangeBar({super.key, required this.label, required this.value, required this.low, required this.high, required this.min, required this.max, this.unit = '', this.digits = 1, this.fault = false});

  final String label;
  final double? value;
  final double low;
  final double high;
  final double min;
  final double max;
  final String unit;
  final int digits;
  final bool fault;

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final v = value;
    final (text, tone) = fault
        ? (app.tr('Sensor fault'), Tone.bad)
        : v == null
            ? (app.tr('No value'), Tone.neutral)
            : v < low
                ? (app.tr('Too low'), Tone.bad)
                : v > high
                    ? (app.tr('Too high'), Tone.bad)
                    : (app.tr('In range'), Tone.good);
    double at(double x) => ((x - min) / (max - min)).clamp(0.0, 1.0);
    final cs = Theme.of(context).colorScheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Muted(label),
            const SizedBox(width: 8),
            Expanded(child: Text(v == null || fault ? '–' : '${v.toStringAsFixed(digits)}$unit', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700))),
            StatusBadge(text, tone: tone),
          ],
        ),
        const SizedBox(height: 6),
        SizedBox(
          height: 16,
          child: LayoutBuilder(
            builder: (context, box) => Stack(
              children: [
                Positioned(left: 0, right: 0, top: 5, height: 6, child: DecoratedBox(decoration: BoxDecoration(color: cs.surfaceContainerHighest, borderRadius: BorderRadius.circular(3)))),
                Positioned(
                  left: box.maxWidth * at(low),
                  width: box.maxWidth * (at(high) - at(low)),
                  top: 5,
                  height: 6,
                  child: DecoratedBox(decoration: BoxDecoration(color: Tone.good.color(context).withValues(alpha: 0.45), borderRadius: BorderRadius.circular(3))),
                ),
                if (v != null && !fault)
                  AnimatedPositioned(
                    duration: const Duration(milliseconds: 500),
                    curve: Curves.easeOut,
                    left: (box.maxWidth - 16) * at(v),
                    child: Container(width: 16, height: 16, decoration: BoxDecoration(color: tone.color(context), shape: BoxShape.circle, border: Border.all(color: cs.surface, width: 3))),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// Cards next to each other, equally high in each row: 2 on a phone, 3 or 4 on a tablet.
class Tiles extends StatelessWidget {
  const Tiles({super.key, required this.children, this.gap = 12});

  final List<Widget> children;
  final double gap;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
        builder: (context, box) {
          final columns = box.maxWidth > 900 ? 4 : (box.maxWidth > 600 ? 3 : 2);
          return Column(
            children: [
              for (var i = 0; i < children.length; i += columns) ...[
                if (i > 0) SizedBox(height: gap),
                IntrinsicHeight(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      for (var j = i; j < i + columns; j++) ...[
                        if (j > i) SizedBox(width: gap),
                        Expanded(child: j < children.length ? children[j] : const SizedBox()),
                      ],
                    ],
                  ),
                ),
              ],
            ],
          );
        },
      );
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.icon, required this.title, this.text, this.tone = Tone.neutral, this.action, this.onAction});

  final IconData icon;
  final String title;
  final String? text;
  final Tone tone;
  final String? action;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 48),
        child: Column(
          children: [
            IconBubble(icon, color: tone.color(context), size: 84),
            const SizedBox(height: 18),
            Text(title, textAlign: TextAlign.center, style: const TextStyle(fontSize: 18, height: 1.4, fontWeight: FontWeight.w700)),
            if (text != null) ...[
              const SizedBox(height: 6),
              Text(text!, textAlign: TextAlign.center, style: TextStyle(fontSize: 14, height: 1.5, color: Theme.of(context).colorScheme.onSurfaceVariant)),
            ],
            if (action != null) ...[const SizedBox(height: 18), FilledButton(onPressed: onAction, child: Text(action!))],
          ],
        ),
      );
}

/// A button that shows its own progress while [onPressed] runs, and cannot be pressed twice.
class BusyButton extends StatefulWidget {
  const BusyButton({super.key, required this.label, required this.onPressed, this.icon, this.tonal = false, this.danger = false, this.expand = false});

  final String label;
  final IconData? icon;
  final Future<void> Function()? onPressed;
  final bool tonal;
  final bool danger;
  final bool expand;

  @override
  State<BusyButton> createState() => _BusyButtonState();
}

class _BusyButtonState extends State<BusyButton> {
  bool _busy = false;

  Future<void> _press() async {
    setState(() => _busy = true);
    try {
      await widget.onPressed!();
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final press = _busy || widget.onPressed == null ? null : _press;
    final bad = Tone.bad.color(context);
    final style = widget.danger
        ? FilledButton.styleFrom(backgroundColor: bad.withValues(alpha: 0.13), foregroundColor: bad)
        : widget.tonal
            ? FilledButton.styleFrom(backgroundColor: cs.primaryContainer, foregroundColor: cs.onPrimaryContainer)
            : null;
    final button = FilledButton(
      style: style,
      onPressed: press,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          if (_busy)
            const Padding(padding: EdgeInsets.only(right: 8), child: SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2)))
          else if (widget.icon != null)
            Padding(padding: const EdgeInsets.only(right: 8), child: Icon(widget.icon, size: 20)),
          Flexible(child: Text(widget.label, textAlign: TextAlign.center)),
        ],
      ),
    );
    return widget.expand ? SizedBox(width: double.infinity, child: button) : button;
  }
}

/// The time that is left, counted down every second from what the device reported at [since].
class Countdown extends StatefulWidget {
  const Countdown({super.key, required this.seconds, required this.since, this.style});

  final int seconds;
  final Object? since;
  final TextStyle? style;

  @override
  State<Countdown> createState() => _CountdownState();
}

class _CountdownState extends State<Countdown> {
  late final Timer _timer = Timer.periodic(const Duration(seconds: 1), (_) => setState(() {}));

  @override
  void initState() {
    super.initState();
    _timer.isActive;
  }

  @override
  void dispose() {
    _timer.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final since = DateTime.tryParse('${widget.since ?? ''}');
    final passed = since == null ? 0 : DateTime.now().difference(since).inSeconds;
    final left = (widget.seconds - (passed > 0 ? passed : 0)).clamp(0, widget.seconds);
    return Text(app.tr('{time} left', {'time': app.clock(left)}), style: widget.style);
  }
}

/// Loads data, shows it as a list, and keeps it fresh from the live events.
/// Old data stays on the screen when a later load fails, with a note that it is old.
class LiveList<T extends Object> extends StatefulWidget {
  const LiveList({super.key, required this.load, required this.builder, this.events = const [], this.padding = const EdgeInsets.fromLTRB(16, 8, 16, 32), this.gap = 14});

  final Future<T> Function(ShfApiClient api) load;
  final List<Widget> Function(BuildContext context, T data, Future<void> Function() reload) builder;
  final List<String> events;
  final EdgeInsets padding;
  final double gap;

  @override
  State<LiveList<T>> createState() => _LiveListState<T>();
}

class _LiveListState<T extends Object> extends State<LiveList<T>> {
  T? _data;
  Object? _error;
  AppState? _app;
  bool _connected = false;
  StreamSubscription<Json>? _sub;
  Timer? _timer;
  DateTime _due = DateTime.now();
  Future<void> _queue = Future.value();

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final app = AppScope.of(context);
    if (_app == null) {
      _app = app;
      _sub = app.events.listen((e) {
        final name = '${e['event'] ?? ''}';
        // Readings arrive all the time: a few seconds between two loads are enough for them
        if (widget.events.any(name.startsWith)) _soon(name.startsWith('sensor.') ? 5000 : 400);
      });
      _load();
    } else if (app.wsConnected && !_connected) {
      _soon(200); // events were missed while the connection was down
    }
    _connected = app.wsConnected;
  }

  @override
  void dispose() {
    _sub?.cancel();
    _timer?.cancel();
    super.dispose();
  }

  void _soon(int ms) {
    final due = DateTime.now().add(Duration(milliseconds: ms));
    if (_timer?.isActive == true && !_due.isAfter(due)) return;
    _timer?.cancel();
    _due = due;
    _timer = Timer(Duration(milliseconds: ms), _load);
  }

  Future<void> _load() => _queue = _queue.then((_) async {
        if (!mounted) return;
        try {
          final data = await widget.load(_app!.api);
          if (mounted) {
            setState(() {
              _data = data;
              _error = null;
            });
          }
        } catch (e) {
          if (mounted) setState(() => _error = e);
        }
      });

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final data = _data;
    final List<Widget> children;
    if (data != null) {
      children = [
        if (_error != null) Notice(app.tr('No connection. What you see may be old.'), icon: Icons.cloud_off_rounded),
        ...widget.builder(context, data, _load),
      ];
    } else if (_error != null) {
      children = [
        EmptyState(icon: Icons.cloud_off_rounded, tone: Tone.bad, title: app.tr('Could not load this page'), text: messageOf(app, _error!), action: app.tr('Try again'), onAction: _load),
      ];
    } else {
      children = [for (var i = 0; i < 4; i++) const _Skeleton()];
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: widget.padding,
        itemCount: children.length,
        separatorBuilder: (_, _) => SizedBox(height: widget.gap),
        itemBuilder: (_, i) => Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 1000), child: SizedBox(width: double.infinity, child: children[i]))),
      ),
    );
  }
}

class _Skeleton extends StatefulWidget {
  const _Skeleton();

  @override
  State<_Skeleton> createState() => _SkeletonState();
}

class _SkeletonState extends State<_Skeleton> with SingleTickerProviderStateMixin {
  late final _pulse = AnimationController(vsync: this, duration: const Duration(milliseconds: 900));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    MediaQuery.disableAnimationsOf(context) ? _pulse.stop() : _pulse.repeat(reverse: true);
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => FadeTransition(
        opacity: Tween(begin: 0.45, end: 1.0).animate(_pulse),
        child: Container(height: 128, decoration: BoxDecoration(color: Theme.of(context).colorScheme.surfaceContainerHighest, borderRadius: BorderRadius.circular(24))),
      );
}

/// A picture that needs the sign-in. The old one stays until the new one is there.
class AuthPhoto extends StatefulWidget {
  const AuthPhoto(this.path, {super.key, required this.label, this.fit = BoxFit.cover});

  final String path;
  final String label;
  final BoxFit fit;

  @override
  State<AuthPhoto> createState() => _AuthPhotoState();
}

class _AuthPhotoState extends State<AuthPhoto> {
  Uint8List? _bytes;
  bool _failed = false;
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!_started) _load();
  }

  @override
  void didUpdateWidget(covariant AuthPhoto old) {
    super.didUpdateWidget(old);
    if (old.path != widget.path) _load();
  }

  Future<void> _load() async {
    _started = true;
    final path = widget.path;
    try {
      final bytes = await AppScope.read(context).api.getBytes(path);
      if (mounted && path == widget.path) {
        setState(() {
          _bytes = bytes;
          _failed = false;
        });
      }
    } catch (_) {
      if (mounted && path == widget.path) setState(() => _failed = true);
    }
  }

  @override
  Widget build(BuildContext context) => ColoredBox(
        color: const Color(0xFF0B1513),
        child: _bytes != null
            ? Image.memory(_bytes!, fit: widget.fit, gaplessPlayback: true, semanticLabel: widget.label)
            : Center(
                child: _failed
                    ? const Icon(Icons.image_not_supported_outlined, size: 36, color: Colors.white70)
                    : const SizedBox.square(dimension: 26, child: CircularProgressIndicator(strokeWidth: 2.5, color: Colors.white70)),
              ),
      );
}

String messageOf(AppState app, Object error) => error is ApiError ? error.message(app.lang) : app.tr('Something went wrong. Try again.');

void showMessage(BuildContext context, String text, {bool error = false}) {
  final cs = Theme.of(context).colorScheme;
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        backgroundColor: error ? cs.error : const Color(0xFF064E47),
        content: Row(
          children: [
            Icon(error ? Icons.error_outline_rounded : Icons.check_circle_rounded, color: error ? cs.onError : Colors.white),
            const SizedBox(width: 12),
            Expanded(child: Text(text, style: TextStyle(fontFamily: 'Geist', fontFamilyFallback: const ['NotoSansKhmer'], height: 1.4, fontWeight: FontWeight.w500, color: error ? cs.onError : Colors.white))),
          ],
        ),
      ),
    );
}

/// Runs a call to the server and tells the person how it went.
Future<bool> act(BuildContext context, Future<void> Function(ShfApiClient api) call, {String? done}) async {
  final app = AppScope.read(context);
  HapticFeedback.lightImpact();
  try {
    await call(app.api);
    if (done != null && context.mounted) showMessage(context, done);
    return true;
  } catch (e) {
    if (context.mounted) showMessage(context, messageOf(app, e), error: true);
    return false;
  }
}

/// A sheet from the bottom, in reach of the thumb. It scrolls and stays above the keyboard.
Future<T?> showSheet<T>(BuildContext context, {required WidgetBuilder builder}) => showModalBottomSheet<T>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (context) => Padding(
        padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
        child: SafeArea(top: false, child: SingleChildScrollView(padding: const EdgeInsets.fromLTRB(20, 0, 20, 20), child: builder(context))),
      ),
    );

Future<bool> confirmSheet(BuildContext context, {required String title, required String text, required String action, IconData icon = Icons.help_outline_rounded, bool danger = false}) async {
  final app = AppScope.read(context);
  final ok = await showSheet<bool>(
    context,
    builder: (context) => Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Center(child: IconBubble(icon, color: danger ? Tone.bad.color(context) : Theme.of(context).colorScheme.primary, size: 64)),
        const SizedBox(height: 14),
        Text(title, textAlign: TextAlign.center, style: const TextStyle(fontSize: 20, height: 1.4, fontWeight: FontWeight.w700)),
        const SizedBox(height: 6),
        Text(text, textAlign: TextAlign.center, style: TextStyle(fontSize: 15, height: 1.5, color: Theme.of(context).colorScheme.onSurfaceVariant)),
        const SizedBox(height: 22),
        FilledButton(
          style: danger ? FilledButton.styleFrom(backgroundColor: Theme.of(context).colorScheme.error, foregroundColor: Theme.of(context).colorScheme.onError) : null,
          onPressed: () => Navigator.pop(context, true),
          child: Text(action),
        ),
        const SizedBox(height: 4),
        TextButton(onPressed: () => Navigator.pop(context, false), child: Text(app.tr('Cancel'))),
      ],
    ),
  );
  return ok == true;
}

/// Asks for a time in minutes with large buttons. Returns null when the person closes the sheet.
Future<int?> minutesSheet(BuildContext context, {required String title, required IconData icon, required Color color, required String action, required int max, int min = 1, int initial = 10, String? text, String? warning}) =>
    showSheet<int>(context, builder: (_) => _MinutesSheet(title: title, icon: icon, color: color, action: action, min: min, max: max, initial: initial.clamp(min, max), text: text, warning: warning));

class _MinutesSheet extends StatefulWidget {
  const _MinutesSheet({required this.title, required this.icon, required this.color, required this.action, required this.min, required this.max, required this.initial, this.text, this.warning});

  final String title;
  final IconData icon;
  final Color color;
  final String action;
  final int min;
  final int max;
  final int initial;
  final String? text;
  final String? warning;

  @override
  State<_MinutesSheet> createState() => _MinutesSheetState();
}

class _MinutesSheetState extends State<_MinutesSheet> {
  late int _minutes = widget.initial;

  void _step(int sign) {
    final size = (sign > 0 ? _minutes >= 10 : _minutes > 10) ? 5 : 1;
    setState(() => _minutes = (_minutes + sign * size).clamp(widget.min, widget.max));
    HapticFeedback.selectionClick();
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final cs = Theme.of(context).colorScheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        CardHeader(icon: widget.icon, color: widget.color, title: widget.title, subtitle: widget.text),
        const SizedBox(height: 18),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceEvenly,
          children: [
            IconButton.filledTonal(iconSize: 30, padding: const EdgeInsets.all(14), tooltip: app.tr('Less'), onPressed: _minutes > widget.min ? () => _step(-1) : null, icon: const Icon(Icons.remove_rounded)),
            Semantics(
              liveRegion: true,
              child: Column(
                children: [
                  Text('$_minutes', style: TextStyle(fontSize: 56, height: 1.1, fontWeight: FontWeight.w800, color: cs.primary)),
                  Muted(app.tr('minutes'), size: 14),
                ],
              ),
            ),
            IconButton.filledTonal(iconSize: 30, padding: const EdgeInsets.all(14), tooltip: app.tr('More time'), onPressed: _minutes < widget.max ? () => _step(1) : null, icon: const Icon(Icons.add_rounded)),
          ],
        ),
        const SizedBox(height: 16),
        Wrap(
          alignment: WrapAlignment.center,
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final m in {5, 10, 15, 30, 60, 120, 240}.where((m) => m >= widget.min && m <= widget.max))
              ChoiceChip(label: Text(m < 60 ? app.tr('{n} min', {'n': m}) : app.tr('{n} h', {'n': m ~/ 60})), selected: _minutes == m, showCheckmark: false, onSelected: (_) => setState(() => _minutes = m)),
          ],
        ),
        if (widget.warning != null) ...[const SizedBox(height: 16), Notice(widget.warning!)],
        const SizedBox(height: 20),
        FilledButton(onPressed: () => Navigator.pop(context, _minutes), child: Text(widget.action)),
      ],
    );
  }
}

class Logo extends StatelessWidget {
  const Logo({super.key, this.size = 44});

  final double size;

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(gradient: ShfTheme.hero, borderRadius: BorderRadius.circular(size * 0.32)),
        child: Icon(Icons.eco_rounded, color: const Color(0xFFF2C14E), size: size * 0.62),
      );
}

/// Opens a page with a title and a back button.
Future<void> openPage(BuildContext context, String title, Widget body, {Widget? action}) => Navigator.of(context).push(
      MaterialPageRoute<void>(builder: (_) => Scaffold(appBar: AppBar(title: Text(title, style: const TextStyle(fontSize: 20))), body: body, floatingActionButton: action)),
    );

/// One line of a menu: icon, text and an arrow.
class MenuRow extends StatelessWidget {
  const MenuRow({super.key, required this.icon, required this.title, this.subtitle, this.color, this.trailing, this.onTap});

  final IconData icon;
  final String title;
  final String? subtitle;
  final Color? color;
  final Widget? trailing;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) => InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          child: Row(
            children: [
              IconBubble(icon, color: color ?? Theme.of(context).colorScheme.primary, size: 40),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: const TextStyle(fontSize: 15, height: 1.4, fontWeight: FontWeight.w600)),
                    if (subtitle != null) Muted(subtitle!),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              trailing ?? (onTap == null ? const SizedBox() : Icon(Icons.chevron_right_rounded, color: Theme.of(context).colorScheme.onSurfaceVariant)),
            ],
          ),
        ),
      );
}

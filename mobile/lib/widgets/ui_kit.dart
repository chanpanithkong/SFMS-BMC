import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../core/api_client.dart';
import '../core/app_state.dart';

enum BadgeTone { emerald, amber, rose, blue, slate }

class StatusBadge extends StatelessWidget {
  final String label;
  final BadgeTone tone;
  final IconData? icon;

  const StatusBadge({super.key, required this.label, this.tone = BadgeTone.slate, this.icon});

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final (bg, fg) = switch (tone) {
      BadgeTone.emerald => dark ? (const Color(0xFF064E3B), const Color(0xFF6EE7B7)) : (const Color(0xFFD1FAE5), const Color(0xFF065F46)),
      BadgeTone.amber => dark ? (const Color(0xFF78350F), const Color(0xFFFCD34D)) : (const Color(0xFFFEF3C7), const Color(0xFF92400E)),
      BadgeTone.rose => dark ? (const Color(0xFF7F1D1D), const Color(0xFFFCA5A5)) : (const Color(0xFFFEE2E2), const Color(0xFF991B1B)),
      BadgeTone.blue => dark ? (const Color(0xFF1E3A8A), const Color(0xFF93C5FD)) : (const Color(0xFFDBEAFE), const Color(0xFF1E40AF)),
      BadgeTone.slate => dark ? (const Color(0xFF334155), const Color(0xFFCBD5E1)) : (const Color(0xFFE2E8F0), const Color(0xFF334155)),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(20)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[Icon(icon, size: 13, color: fg), const SizedBox(width: 4)],
          Text(label, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: fg)),
        ],
      ),
    );
  }
}

class StatCard extends StatelessWidget {
  final String label;
  final String value;
  final String? subvalue;
  final IconData icon;
  final Color? accent;

  const StatCard({
    super.key,
    required this.label,
    required this.value,
    this.subvalue,
    required this.icon,
    this.accent,
  });

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final color = accent ?? cs.primary;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, size: 18, color: color),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    label,
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(color: cs.onSurface.withValues(alpha: 0.7)),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Text(value, style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700, color: color)),
            if (subvalue != null) ...[
              const SizedBox(height: 2),
              Text(subvalue!, style: Theme.of(context).textTheme.bodySmall?.copyWith(color: cs.onSurface.withValues(alpha: 0.65))),
            ],
          ],
        ),
      ),
    );
  }
}

class SectionCard extends StatelessWidget {
  final String title;
  final String? subtitle;
  final Widget? trailing;
  final Widget child;

  const SectionCard({
    super.key,
    required this.title,
    this.subtitle,
    this.trailing,
    required this.child,
  });

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(title, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                      if (subtitle != null)
                        Text(subtitle!, style: Theme.of(context).textTheme.bodySmall?.copyWith(color: cs.onSurface.withValues(alpha: 0.65))),
                    ],
                  ),
                ),
                ?trailing,
              ],
            ),
            const SizedBox(height: 12),
            child,
          ],
        ),
      ),
    );
  }
}

class AuthPhotoView extends StatefulWidget {
  final String apiPath;
  final double height;

  const AuthPhotoView({super.key, required this.apiPath, this.height = 180});

  @override
  State<AuthPhotoView> createState() => _AuthPhotoViewState();
}

class _AuthPhotoViewState extends State<AuthPhotoView> {
  Future<Uint8List>? _future;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _future ??= AppScope.of(context).api.getBytes(widget.apiPath);
  }

  @override
  void didUpdateWidget(covariant AuthPhotoView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.apiPath != widget.apiPath) {
      _future = AppScope.of(context).api.getBytes(widget.apiPath);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(10),
      child: Container(
        height: widget.height,
        width: double.infinity,
        color: Theme.of(context).colorScheme.surfaceContainerHighest,
        child: FutureBuilder<Uint8List>(
          future: _future,
          builder: (context, snap) {
            if (snap.connectionState == ConnectionState.waiting) {
              return const Center(child: CircularProgressIndicator(strokeWidth: 2));
            }
            if (snap.hasError || !snap.hasData) {
              return const Center(child: Icon(Icons.broken_image_outlined, size: 36));
            }
            return Image.memory(snap.data!, fit: BoxFit.cover, width: double.infinity, height: widget.height);
          },
        ),
      ),
    );
  }
}

void showApiSnack(BuildContext context, Object errorOrMessage, {bool isError = false}) {
  final app = AppScope.of(context);
  final text = errorOrMessage is ApiError ? errorOrMessage.message(app.lang) : errorOrMessage.toString();
  ScaffoldMessenger.of(context).showSnackBar(
    SnackBar(
      content: Text(text),
      backgroundColor: isError ? Theme.of(context).colorScheme.error : null,
    ),
  );
}

Future<bool> showConfirmDialog(BuildContext context, {required String title, required String message, String? confirmLabel, bool danger = false}) async {
  final app = AppScope.of(context);
  final res = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(title),
      content: Text(message),
      actions: [
        TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(app.tr('Cancel'))),
        FilledButton(
          style: danger ? FilledButton.styleFrom(backgroundColor: Theme.of(ctx).colorScheme.error) : null,
          onPressed: () => Navigator.pop(ctx, true),
          child: Text(confirmLabel ?? app.tr('Confirm action')),
        ),
      ],
    ),
  );
  return res == true;
}

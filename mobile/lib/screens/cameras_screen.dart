import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../widgets/ui_kit.dart';

class CamerasScreen extends StatefulWidget {
  const CamerasScreen({super.key});

  @override
  State<CamerasScreen> createState() => _CamerasScreenState();
}

class _CamerasScreenState extends State<CamerasScreen> {
  List<Map<String, dynamic>> _cameras = [];
  bool _loading = true;
  int _refreshTick = 0;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_loading && _cameras.isEmpty) _load();
  }

  Future<void> _load() async {
    final app = AppScope.of(context);
    setState(() => _loading = true);
    try {
      final list = await app.api.request('/cameras') as List<dynamic>;
      if (!mounted) return;
      setState(() {
        _cameras = list.whereType<Map<String, dynamic>>().toList();
        _refreshTick++;
        _loading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        showApiSnack(context, e, isError: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_cameras.isEmpty) return Center(child: Text(app.tr('No data yet.')));

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _cameras.length,
        separatorBuilder: (_, _) => const SizedBox(height: 14),
        itemBuilder: (context, i) {
          final c = _cameras[i];
          final online = c['online'] == true;
          final zone = c['zone'] as Map<String, dynamic>?;
          return SectionCard(
            title: app.pick(c),
            subtitle: zone != null ? app.pick(zone) : null,
            trailing: StatusBadge(label: online ? app.tr('Online') : app.tr('Offline'), tone: online ? BadgeTone.emerald : BadgeTone.rose),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                AuthPhotoView(apiPath: '/cameras/${c['id']}/photo?t=$_refreshTick', height: 200),
                const SizedBox(height: 8),
                Align(
                  alignment: Alignment.centerRight,
                  child: TextButton.icon(
                    onPressed: () => setState(() => _refreshTick++),
                    icon: const Icon(Icons.refresh, size: 18),
                    label: Text(app.tr('Refresh')),
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}

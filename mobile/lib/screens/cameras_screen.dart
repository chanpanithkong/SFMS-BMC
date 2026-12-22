import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/format.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'alerts_screen.dart';

class CamerasScreen extends StatelessWidget {
  const CamerasScreen({super.key});

  @override
  Widget build(BuildContext context) => LiveList<List<Json>>(
        events: const ['camera.'],
        load: (api) async => asList(await api.request('/cameras')),
        builder: (context, cameras, reload) {
          final app = AppScope.of(context);
          return [
            if (cameras.isEmpty)
              EmptyState(icon: Icons.videocam_off_rounded, title: app.tr('No cameras yet'), text: app.tr('An admin adds cameras on the website.'))
            else
              _Refresher(reload),
            for (final c in cameras)
              AppCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    CardHeader(
                      icon: Icons.videocam_rounded,
                      color: Tone.info.color(context),
                      title: app.pick(c),
                      subtitle: c['zone'] == null ? null : app.pick(asMap(c['zone'])),
                      trailing: c['online'] == null ? StatusBadge(app.tr('Checking')) : OnlineBadge(c['online'] == true),
                    ),
                    const SizedBox(height: 12),
                    if (c['online'] == false) ...[
                      Notice(app.tr(cameraReasons[c['reason']] ?? 'The camera cannot be reached. Check its address, its power and the network.'), tone: Tone.bad, icon: Icons.videocam_off_rounded),
                      const SizedBox(height: 12),
                    ],
                    if (c['photo_ts'] != null)
                      PhotoTile(path: '/cameras/${c['id']}/photo?t=${Uri.encodeQueryComponent('${c['photo_ts']}')}', title: app.pick(c), time: app.dateTime(c['photo_ts']))
                    else
                      Muted(app.tr('No photo yet')),
                  ],
                ),
              ),
          ];
        },
      );
}

/// Asks for newer photos while the page is open.
class _Refresher extends StatefulWidget {
  const _Refresher(this.reload);

  final Future<void> Function() reload;

  @override
  State<_Refresher> createState() => _RefresherState();
}

class _RefresherState extends State<_Refresher> {
  late final Timer _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(seconds: 15), (_) => widget.reload());
  }

  @override
  void dispose() {
    _timer.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Muted(AppScope.of(context).tr('The photos renew by themselves. Live video is on the website.'));
}

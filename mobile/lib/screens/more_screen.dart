import 'package:material_ui/material_ui.dart';

import '../core/app_state.dart';
import '../core/labels.dart';
import '../core/theme.dart';
import '../widgets/ui_kit.dart';
import 'admin_screens.dart';
import 'cameras_screen.dart';
import 'profile_screen.dart';
import 'schedules_screen.dart';

class MoreScreen extends StatelessWidget {
  const MoreScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    Widget row(IconData icon, String title, Widget page, Tone tone, {Widget? action}) =>
        MenuRow(icon: icon, title: app.tr(title), color: tone.color(context), onTap: () => openPage(context, app.tr(title), page, action: action));
    Widget group(List<Widget> rows) => AppCard(padding: const EdgeInsets.symmetric(vertical: 8), child: Column(children: rows));
    final children = [
      AppCard(
        onTap: () => openPage(context, app.tr('My profile'), const ProfileScreen()),
        child: Row(
          children: [
            const Avatar(),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('${app.user?['display_name'] ?? app.user?['username'] ?? ''}', style: const TextStyle(fontSize: 17, height: 1.4, fontWeight: FontWeight.w700)),
                  Muted('${app.tr(roleNames[app.user?['role']] ?? 'User')} · ${app.tr('My profile')}'),
                ],
              ),
            ),
            const Icon(Icons.chevron_right_rounded),
          ],
        ),
      ),
      group([
        row(Icons.videocam_rounded, 'Cameras', const CamerasScreen(), Tone.info),
        row(Icons.schedule_rounded, 'Schedules', const SchedulesScreen(), Tone.warn),
      ]),
      if (app.can('admin')) ...[
        SectionTitle(app.tr('Administration')),
        group([
          row(Icons.memory_rounded, 'Devices', const AdminDevicesScreen(), Tone.good),
          row(Icons.map_rounded, 'Zones', const AdminZonesScreen(), Tone.good),
          row(Icons.camera_outdoor_rounded, 'Camera settings', const AdminCamerasScreen(), Tone.info),
          row(Icons.tune_rounded, 'Alert rules', const AdminAlertRulesScreen(), Tone.warn),
          row(Icons.people_alt_rounded, 'Users', const AdminUsersScreen(), Tone.info),
          row(Icons.receipt_long_rounded, 'Audit log', const AdminAuditLogScreen(), Tone.neutral),
          row(Icons.monitor_heart_rounded, 'System health', const AdminSystemHealthScreen(), Tone.bad),
        ]),
      ],
      BusyButton(
        label: app.tr('Sign out'),
        icon: Icons.logout_rounded,
        danger: true,
        expand: true,
        onPressed: () async {
          final ok = await confirmSheet(context, icon: Icons.logout_rounded, title: app.tr('Sign out?'), text: app.tr('You need your password to sign in again.'), action: app.tr('Sign out'));
          if (ok) await app.logout();
        },
      ),
    ];
    return ListView.separated(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
      itemCount: children.length,
      separatorBuilder: (_, _) => const SizedBox(height: 14),
      itemBuilder: (_, i) => Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 1000), child: children[i])),
    );
  }
}

class Avatar extends StatelessWidget {
  const Avatar({super.key, this.name, this.size = 56});

  final String? name;
  final double size;

  @override
  Widget build(BuildContext context) {
    final user = AppScope.of(context).user;
    final text = (name ?? '${user?['display_name'] ?? user?['username'] ?? ''}').trim();
    return ExcludeSemantics(
      child: Container(
        width: size,
        height: size,
        alignment: Alignment.center,
        decoration: BoxDecoration(gradient: ShfTheme.hero, borderRadius: BorderRadius.circular(size * 0.36)),
        child: Text(text.isEmpty ? '?' : text.characters.first.toUpperCase(), style: TextStyle(fontSize: size * 0.42, height: 1.3, fontWeight: FontWeight.w800, color: Colors.white)),
      ),
    );
  }
}

import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:package_info_plus/package_info_plus.dart';

import 'src/data/database.dart';
import 'src/providers.dart';
import 'src/services/notifier.dart';
import 'src/services/worker.dart';
import 'src/ui/app.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final PackageInfo info = await PackageInfo.fromPlatform();
  final LocalNotifier notifier = LocalNotifier();
  final GoRouter router = createRouter();
  await notifier.initialise(onTap: router.go);
  final String? launchRoute = await notifier.launchRoute();
  if (launchRoute != null) {
    router.go(launchRoute);
  }
  runApp(
    ProviderScope(
      overrides: [
        databaseProvider.overrideWithValue(AppDatabase.onDevice()),
        notifierProvider.overrideWithValue(notifier),
        appVersionProvider.overrideWithValue(info.version),
        permissionRequestProvider.overrideWithValue(notifier.requestPermission),
      ],
      child: JobRadarApp(router: router),
    ),
  );
  unawaited(scheduleBackgroundCheck());
  unawaited(notifier.requestPermission());
}

/// The hourly background check (FR-34) with WorkManager. Android decides the exact times and
/// may delay or skip runs to save battery.
library;

import 'package:flutter/widgets.dart';
import 'package:http/http.dart' as http;
import 'package:package_info_plus/package_info_plus.dart';
import 'package:workmanager/workmanager.dart';

import '../data/database.dart';
import '../data/remote.dart';
import '../data/store.dart';
import 'notifier.dart';
import 'sync.dart';

const String _taskName = 'jobradar.hourly-check';

/// Entry point of the background isolate: it starts with nothing, so it builds its own services.
@pragma('vm:entry-point')
void backgroundDispatcher() {
  Workmanager().executeTask((String task, Map<String, dynamic>? input) async {
    WidgetsFlutterBinding.ensureInitialized();
    final AppDatabase database = AppDatabase.onDevice();
    final http.Client client = http.Client();
    try {
      final LocalNotifier notifier = LocalNotifier();
      await notifier.initialise();
      final PackageInfo info = await PackageInfo.fromPlatform();
      await SyncService(
        store: Store(database),
        remote: Remote(client),
        notifier: notifier,
        now: DateTime.now,
        appVersion: info.version,
      ).run(background: true);
      return true;
    } finally {
      client.close();
      await database.close();
    }
  });
}

Future<void> scheduleBackgroundCheck() async {
  await Workmanager().initialize(backgroundDispatcher);
  await Workmanager().registerPeriodicTask(
    _taskName,
    _taskName,
    frequency: const Duration(hours: 1),
    constraints: Constraints(networkType: NetworkType.connected),
    existingWorkPolicy: ExistingPeriodicWorkPolicy.keep,
  );
}

/// Starts the whole app on a fake server and an in-memory database.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/data/database.dart';
import 'package:jobradar/src/data/store.dart';
import 'package:jobradar/src/providers.dart';
import 'package:jobradar/src/ui/app.dart';
import 'package:material_ui/material_ui.dart';

import 'fixtures.dart';

class TestApp {
  TestApp({FakeServer? server}) : server = server ?? FakeServer();

  final FakeServer server;
  final AppDatabase db = testDatabase();
  final FakePlatform platform = FakePlatform();
  final FakeNotifier notifier = FakeNotifier();
  DateTime now = noon;
  late final Store store = Store(db);

  /// Pumps the app at [location] with a tall window, so lists are not cut off.
  /// On a real device, pass [tallWindow] false to keep the device's own screen.
  Future<void> start(
    WidgetTester tester, {
    String location = '/',
    bool tallWindow = true,
  }) async {
    if (tallWindow) {
      tester.view.physicalSize = const Size(1080, 9000);
      tester.view.devicePixelRatio = 2.5;
      addTearDown(tester.view.reset);
    }
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          databaseProvider.overrideWithValue(db),
          notifierProvider.overrideWithValue(notifier),
          appVersionProvider.overrideWithValue('0.3.0'),
          httpClientProvider.overrideWithValue(server.client),
          platformProvider.overrideWithValue(platform),
          clockProvider.overrideWithValue(() => now),
        ],
        child: JobRadarApp(router: createRouter(initialLocation: location)),
      ),
    );
    await tester.pumpAndSettle();
  }
}

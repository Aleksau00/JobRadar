/// Connects Firebase Cloud Messaging to [PushHandler]: subscribes to the topic and receives the
/// data messages, with the app open or not.
library;

import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/widgets.dart';
import 'package:http/http.dart' as http;
import 'package:package_info_plus/package_info_plus.dart';

import '../data/database.dart';
import '../data/remote.dart';
import '../data/store.dart';
import 'notifier.dart';
import 'push.dart';
import 'sync.dart';

/// Must match `push.topic` in `config/filters.yaml`.
const String pushTopic = 'jobs';

/// Messages are handled one at a time: several of one run arrive together.
Future<void> _queue = Future<void>.value();

Future<void> _inTurn(Future<void> Function() work) =>
    _queue = _queue.then((_) => work()).catchError((Object error) {
      // One bad message must not stop the ones behind it.
      debugPrint('push handling failed: $error');
    });

PushHandler _handler(
  Store store,
  Notifier notifier,
  http.Client client,
  String appVersion,
) => PushHandler(
  store: store,
  notifier: notifier,
  now: DateTime.now,
  sync: SyncService(
    store: store,
    remote: Remote(client),
    notifier: notifier,
    now: DateTime.now,
    appVersion: appVersion,
  ),
);

/// Entry point for messages that arrive while the app is not on screen. It runs in its own
/// isolate, which starts with nothing, so it builds its own services.
@pragma('vm:entry-point')
Future<void> onBackgroundMessage(RemoteMessage message) => _inTurn(() async {
  WidgetsFlutterBinding.ensureInitialized();
  final AppDatabase database = AppDatabase.onDevice();
  final http.Client client = http.Client();
  try {
    final LocalNotifier notifier = LocalNotifier();
    await notifier.initialise();
    final PackageInfo info = await PackageInfo.fromPlatform();
    await _handler(
      Store(database),
      notifier,
      client,
      info.version,
    ).handle(message.data);
  } finally {
    client.close();
    await database.close();
  }
});

/// Called once when the app starts. A build without `google-services.json`, or a phone without
/// Google Play services, ends up in the catch and relies on the hourly check.
Future<void> startPush(
  AppDatabase database,
  Notifier notifier,
  String appVersion,
) async {
  final Store store = Store(database);
  try {
    await Firebase.initializeApp();
    FirebaseMessaging.onBackgroundMessage(onBackgroundMessage);
    final PushHandler handler = _handler(
      store,
      notifier,
      http.Client(),
      appVersion,
    );
    FirebaseMessaging.onMessage.listen(
      (RemoteMessage message) =>
          unawaited(_inTurn(() => handler.handle(message.data))),
    );
    await FirebaseMessaging.instance.subscribeToTopic(pushTopic);
    await store.writeTime(Keys.pushSubscribedAt, DateTime.now());
  } on Exception catch (error) {
    debugPrint('push is off: $error');
  }
}

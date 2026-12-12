/// Local notifications behind a small interface, so tests can record what would be shown.
library;

import 'package:flutter_local_notifications/flutter_local_notifications.dart';

/// Android notification channels (FR-28).
enum NotificationChannelId {
  jobs('jobs', 'Jobs', Importance.high),
  quietJobs('quiet_jobs', 'Quiet jobs', Importance.low),
  deadlines('deadlines', 'Deadlines', Importance.high),
  system('system', 'System', Importance.defaultImportance);

  const NotificationChannelId(this.id, this.label, this.importance);
  final String id;
  final String label;
  final Importance importance;
}

class AppNotification {
  const AppNotification({
    required this.id,
    required this.title,
    required this.body,
    required this.channel,
    required this.payload,
  });

  final int id;
  final String title;
  final String body;
  final NotificationChannelId channel;

  /// The app route to open when tapped, such as `/job/infostud-1`.
  final String payload;
}

abstract interface class Notifier {
  Future<void> show(AppNotification notification);
}

class LocalNotifier implements Notifier {
  LocalNotifier([FlutterLocalNotificationsPlugin? plugin])
    : _plugin = plugin ?? FlutterLocalNotificationsPlugin();

  final FlutterLocalNotificationsPlugin _plugin;

  AndroidFlutterLocalNotificationsPlugin? get _android => _plugin
      .resolvePlatformSpecificImplementation<
        AndroidFlutterLocalNotificationsPlugin
      >();

  /// Creates the channels. [onTap] receives the payload of a tapped notification.
  Future<void> initialise({void Function(String route)? onTap}) async {
    await _plugin.initialize(
      settings: const InitializationSettings(
        android: AndroidInitializationSettings('@drawable/ic_notification'),
      ),
      onDidReceiveNotificationResponse: (NotificationResponse response) {
        final String? route = response.payload;
        if (route != null) {
          onTap?.call(route);
        }
      },
    );
    for (final NotificationChannelId channel in NotificationChannelId.values) {
      await _android?.createNotificationChannel(
        AndroidNotificationChannel(
          channel.id,
          channel.label,
          importance: channel.importance,
        ),
      );
    }
  }

  /// The route of the notification that started the app, if one did.
  Future<String?> launchRoute() async {
    final NotificationAppLaunchDetails? details = await _plugin
        .getNotificationAppLaunchDetails();
    return details?.didNotificationLaunchApp ?? false
        ? details?.notificationResponse?.payload
        : null;
  }

  /// Asks for the Android 13+ notification permission.
  Future<bool> requestPermission() async =>
      await _android?.requestNotificationsPermission() ?? false;

  @override
  Future<void> show(AppNotification notification) => _plugin.show(
    id: notification.id,
    title: notification.title,
    body: notification.body,
    notificationDetails: NotificationDetails(
      android: AndroidNotificationDetails(
        notification.channel.id,
        notification.channel.label,
        importance: notification.channel.importance,
        styleInformation: BigTextStyleInformation(notification.body),
      ),
    ),
    payload: notification.payload,
  );
}

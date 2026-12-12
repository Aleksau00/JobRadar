/// Local notifications behind a small interface, so tests can record what would be shown.
library;

import 'package:flutter_local_notifications/flutter_local_notifications.dart';

/// FNV-1a. `String.hashCode` is not guaranteed to be the same from one run to the next.
int stableId(String text) {
  int hash = 0x811c9dc5;
  for (final int unit in text.codeUnits) {
    hash = ((hash ^ unit) * 0x01000193) & 0x7fffffff;
  }
  return 1000 + hash % 0x7ffff000;
}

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
    this.groupKey,
    this.groupSummary = false,
  });

  final int id;
  final String title;
  final String body;
  final NotificationChannelId channel;

  /// The app route to open when tapped, such as `/job/infostud-1`.
  final String payload;

  /// Notifications with the same key are stacked by Android (assumption A5).
  final String? groupKey;

  /// The one line that stands for a collapsed group; it never makes a sound itself.
  final bool groupSummary;
}

abstract interface class Notifier {
  Future<void> show(AppNotification notification);

  /// The body of every notification of a group that is still on screen, by notification id,
  /// without the group's summary.
  Future<Map<int, String>> groupLines(String groupKey);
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
  Future<Map<int, String>> groupLines(String groupKey) async {
    final List<ActiveNotification> active =
        await _android?.getActiveNotifications() ?? <ActiveNotification>[];
    return <int, String>{
      for (final ActiveNotification n in active)
        // The summary is told apart by having the group's own id.
        if (n.groupKey == groupKey &&
            n.id != null &&
            n.id != stableId(groupKey))
          n.id!: n.body ?? '',
    };
  }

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
        groupKey: notification.groupKey,
        setAsGroupSummary: notification.groupSummary,
        groupAlertBehavior: notification.groupKey == null
            ? GroupAlertBehavior.all
            : GroupAlertBehavior.children,
      ),
    ),
    payload: notification.payload,
  );
}

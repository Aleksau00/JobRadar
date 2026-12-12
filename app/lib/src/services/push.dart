/// What one FCM data message does on the phone (prd.md §8.5, §10.4). Plain Dart, so it is
/// tested without Firebase; `firebase_push.dart` connects it to the plugin.
library;

import 'dart:convert';

import '../data/store.dart';
import '../domain/alert.dart';
import '../domain/job.dart';
import '../domain/settings.dart';
import '../domain/tracking.dart';
import 'notifier.dart';
import 'sync.dart';

/// More than this many notifications of one run collapse under a summary (assumption A5).
const int groupSummaryAbove = 3;

class PushHandler {
  PushHandler({
    required this.store,
    required this.notifier,
    required this.sync,
    required this.now,
  });

  final Store store;
  final Notifier notifier;
  final SyncService sync;
  final DateTime Function() now;

  /// [data] is the message's data map, as `scraper/posaoradar/fcm.py` writes it.
  Future<void> handle(Map<String, Object?> data) async {
    await store.writeTime(Keys.lastPushAt, now());
    switch (data['type']) {
      case 'job':
        await _job(data);
        // After notifying: a slow download must not delay the alert.
        await sync.refreshAfterPush();
      case 'system':
        await _system(data);
    }
  }

  Future<void> _job(Map<String, Object?> data) async {
    final Job? job = _parse(data['job']);
    if (job == null) {
      return;
    }
    final DateTime time = now();
    final AppSettings settings = await store.settings();
    final HiddenJobs hidden = await store.hidden();
    final AlertDecision decision = decideAlert(
      job,
      settings,
      alreadyShown: (await store.shownIds()).contains(job.id),
      hidden: hidden.contains(job),
      now: time,
    );
    switch (decision) {
      case SkipAlert():
        return;
      case HoldAlert(:final AlertMode mode):
        await _keep(job);
        if (await store.claim(job.id, mode.name, time)) {
          await store.hold(
            HeldJob(
              jobId: job.id,
              title: jobLine(job),
              mode: mode,
              heldAt: time,
            ),
          );
        }
      case ShowAlert(:final AlertMode mode):
        await _keep(job);
        if (await store.claim(job.id, mode.name, time)) {
          await _show(job, mode, data['run']);
        }
    }
  }

  static Job? _parse(Object? encoded) {
    if (encoded is! String) {
      return null;
    }
    try {
      return Job.tryParse(jsonDecode(encoded));
    } on FormatException {
      return null;
    }
  }

  /// The detail screen opens from this copy until the feed lists the job.
  Future<void> _keep(Job job) async {
    final Feed? feed = await store.feed();
    if (feed?.byId(job.id) == null) {
      await store.write(Keys.pushedJob(job.id), jsonEncode(job.raw));
    }
  }

  Future<void> _show(Job job, AlertMode mode, Object? run) async {
    final String? group = run is String ? 'run:$run' : null;
    final NotificationChannelId channel = mode == AlertMode.sound
        ? NotificationChannelId.jobs
        : NotificationChannelId.quietJobs;
    final AppNotification notification = AppNotification(
      id: stableId('job:${job.id}'),
      title: '${job.tier.label}: ${job.title}',
      body: jobLine(job),
      channel: channel,
      payload: jobRoute(job.id),
      groupKey: group,
    );
    await notifier.show(notification);
    if (group == null) {
      return;
    }
    final Map<int, String> lines = await notifier.groupLines(group);
    // Android may not list the one just posted yet.
    lines[notification.id] = notification.body;
    if (lines.length > groupSummaryAbove) {
      await notifier.show(
        AppNotification(
          id: stableId(group),
          title: '${lines.length} new jobs',
          body: lines.values.take(6).join('\n'),
          channel: channel,
          payload: '/',
          groupKey: group,
          groupSummary: true,
        ),
      );
    }
  }

  /// Source health and test messages (FR-22). Silent during quiet hours.
  Future<void> _system(Map<String, Object?> data) async {
    final Object? title = data['title'];
    final Object? body = data['body'];
    if (title is! String || body is! String) {
      return;
    }
    final bool quiet = isQuiet(now(), await store.settings());
    await notifier.show(
      AppNotification(
        id: stableId('system:$title'),
        title: 'System: $title',
        body: body,
        channel: quiet
            ? NotificationChannelId.quietJobs
            : NotificationChannelId.system,
        payload: '/status',
      ),
    );
  }
}

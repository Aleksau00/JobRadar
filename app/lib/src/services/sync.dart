/// One refresh: fetch the feed, then everything that follows from it. Runs when the app opens,
/// on pull-to-refresh and in the hourly background check (FR-30 to FR-34).
library;

import '../data/remote.dart';
import '../data/store.dart';
import '../domain/alert.dart';
import '../domain/job.dart';
import '../domain/settings.dart';
import '../domain/tracking.dart';
import '../domain/version.dart';
import 'notifier.dart';

const Duration staleAfter = Duration(hours: 3);
const Duration safetyNetWindow = Duration(hours: 24);
const Duration updateCheckInterval = Duration(days: 1);

/// Pushes of one run arrive within seconds of each other: one download serves them all.
const Duration pushRefreshInterval = Duration(minutes: 1);

/// Fixed notification ids; reminders and updates get a stable id per job.
const int summaryNotificationId = 1;
const int digestNotificationId = 2;
const int staleNotificationId = 3;

bool isStale(Feed feed, DateTime now) =>
    now.difference(feed.generatedAt) > staleAfter;

class SyncService {
  SyncService({
    required this.store,
    required this.remote,
    required this.notifier,
    required this.now,
    required this.appVersion,
  });

  final Store store;
  final Remote remote;
  final Notifier notifier;
  final DateTime Function() now;
  final String appVersion;

  /// [background] is true in the scheduled check, where the user is not looking at the list, so
  /// new jobs are announced. Returns the error message when the feed could not be fetched; the
  /// cached feed, reminders and the watchdog are still handled.
  Future<String?> run({required bool background}) async {
    final String? error = await _download();
    final Feed? feed = await store.feed();
    final AppSettings settings = await store.settings();
    if (feed != null) {
      final bool firstRun = await store.read(Keys.baselineDone) == null;
      if (firstRun) {
        await _takeBaseline(feed);
      } else if (background) {
        await _announceNewJobs(feed, settings);
      }
      await _refreshTracked(feed, settings);
      await _watchdog(feed, settings);
    }
    await _digest(settings);
    await _reminders(settings);
    await checkForUpdate();
    if (background) {
      await store.writeTime(Keys.lastBackgroundRun, now());
    }
    return error;
  }

  /// The refresh that follows a push (FR-30).
  Future<void> refreshAfterPush() async {
    final DateTime? fetched = await store.readTime(Keys.feedFetchedAt);
    if (fetched == null || now().difference(fetched) >= pushRefreshInterval) {
      await run(background: false);
    }
  }

  Future<String?> _download() async {
    try {
      final FeedDownload download = await remote.fetchFeed();
      await store.write(Keys.feed, download.feedJson);
      final String? meta = download.metaJson;
      if (meta != null) {
        await store.write(Keys.meta, meta);
      }
      await store.writeTime(Keys.feedFetchedAt, now());
      await store.remove(Keys.fetchError);
      // The feed now has these, so the copies taken from their pushes are done with.
      final Feed? feed = await store.feed();
      await store.removePushedJobs(feed?.jobs.map((Job j) => j.id) ?? []);
      return null;
    } on Exception catch (error) {
      final String message = error is FormatException
          ? 'The feed could not be read. The app may need an update.'
          : 'Could not reach the feed. Showing the saved copy.';
      await store.write(Keys.fetchError, message);
      return message;
    }
  }

  /// Jobs already listed at first start are not news.
  Future<void> _takeBaseline(Feed feed) async {
    for (final Job job in feed.jobs) {
      await store.markShown(job.id, 'baseline', now());
    }
    await store.writeTime(Keys.baselineDone, now());
  }

  /// The safety net of FR-34: one summary of alertable jobs from the last 24 hours that the
  /// phone never showed.
  Future<void> _announceNewJobs(Feed feed, AppSettings settings) async {
    final DateTime time = now();
    final Set<String> shown = await store.shownIds();
    final HiddenJobs hidden = await store.hidden();
    final List<(Job, AlertMode)> announce = <(Job, AlertMode)>[];
    for (final Job job in feed.jobs) {
      if (time.difference(job.firstSeenAt) > safetyNetWindow) {
        continue;
      }
      final AlertDecision decision = decideAlert(
        job,
        settings,
        alreadyShown: shown.contains(job.id),
        hidden: hidden.contains(job),
        now: time,
      );
      switch (decision) {
        case ShowAlert(:final AlertMode mode):
          announce.add((job, mode));
        case HoldAlert(:final AlertMode mode):
          await store.hold(
            HeldJob(
              jobId: job.id,
              title: jobLine(job),
              mode: mode,
              heldAt: time,
            ),
          );
          await store.markShown(job.id, mode.name, time);
        case SkipAlert():
          break;
      }
    }
    if (announce.isEmpty) {
      return;
    }
    // Loudest first, so the summary starts with what matters.
    announce.sort((a, b) => a.$1.tier.index.compareTo(b.$1.tier.index));
    final bool sound = announce.any((e) => e.$2 == AlertMode.sound);
    final (Job first, _) = announce.first;
    await notifier.show(
      AppNotification(
        id: summaryNotificationId,
        title: announce.length == 1
            ? '${first.tier.label}: ${first.title}'
            : '${announce.length} new jobs',
        body: announce.length == 1
            ? jobLine(first)
            : announce.map((e) => jobLine(e.$1)).take(6).join('\n'),
        channel: sound
            ? NotificationChannelId.jobs
            : NotificationChannelId.quietJobs,
        payload: announce.length == 1 ? jobRoute(first.id) : '/',
      ),
    );
    for (final (Job job, AlertMode mode) in announce) {
      await store.markShown(job.id, mode.name, time);
    }
  }

  /// FR-29: one notification listing the jobs held during quiet hours.
  Future<void> _digest(AppSettings settings) async {
    final List<HeldJob> held = await store.held();
    if (held.isEmpty || !digestDue(held.first.heldAt, now(), settings)) {
      return;
    }
    final HiddenJobs hidden = await store.hidden();
    final List<HeldJob> visible = held
        .where((h) => !hidden.ids.contains(h.jobId))
        .toList();
    if (visible.isNotEmpty) {
      await notifier.show(
        AppNotification(
          id: digestNotificationId,
          title: visible.length == 1
              ? 'Overnight: 1 new job'
              : 'Overnight: ${visible.length} new jobs',
          body: visible.map((h) => h.title).take(6).join('\n'),
          channel: visible.any((h) => h.mode == AlertMode.sound)
              ? NotificationChannelId.jobs
              : NotificationChannelId.quietJobs,
          payload: visible.length == 1 ? jobRoute(visible.single.jobId) : '/',
        ),
      );
    }
    await store.clearHeld();
  }

  /// FR-32: once per deadline, for saved jobs not yet applied to.
  Future<void> _reminders(AppSettings settings) async {
    final DateTime time = now();
    if (isQuiet(time, settings)) {
      return;
    }
    for (final TrackedJob tracked in await store.tracked()) {
      final int? days = tracked.job.daysLeft(time);
      if (tracked.hasApplied ||
          days == null ||
          days < 0 ||
          days > settings.reminderDays) {
        continue;
      }
      final String key = Keys.reminded(tracked.job.id);
      final String deadline = tracked.job.deadline!.toIso8601String();
      if (await store.read(key) == deadline) {
        continue;
      }
      await notifier.show(
        AppNotification(
          id: stableId('reminder:${tracked.job.id}'),
          title: switch (days) {
            0 => 'Closes today',
            1 => 'Closes tomorrow',
            _ => 'Closes in $days days',
          },
          body: jobLine(tracked.job),
          channel: NotificationChannelId.deadlines,
          payload: jobRoute(tracked.job.id),
        ),
      );
      await store.write(key, deadline);
    }
  }

  /// FR-19: keep pipeline snapshots current and mention changes quietly.
  Future<void> _refreshTracked(Feed feed, AppSettings settings) async {
    for (final TrackedJob tracked in await store.tracked()) {
      final Job? latest = feed.byId(tracked.job.id);
      if (latest == null) {
        continue;
      }
      final bool changed = latest.updatedAt.isAfter(tracked.job.updatedAt);
      final bool mention = changed && tracked.stage != Stage.rejected;
      // Wait until the morning, so the change is not lost.
      if (mention && isQuiet(now(), settings)) {
        continue;
      }
      await store.updateSnapshot(latest);
      if (mention) {
        await notifier.show(
          AppNotification(
            id: stableId('updated:${latest.id}'),
            title: 'Updated: ${latest.title}',
            body: jobLine(latest),
            channel: NotificationChannelId.quietJobs,
            payload: jobRoute(latest.id),
          ),
        );
      }
    }
  }

  /// FR-31: one *System* notification per stale feed, in daytime only.
  Future<void> _watchdog(Feed feed, AppSettings settings) async {
    if (!isStale(feed, now()) || isQuiet(now(), settings)) {
      return;
    }
    final String stamp = feed.generatedAt.toIso8601String();
    if (await store.read(Keys.staleNotified) == stamp) {
      return;
    }
    final int hours = now().difference(feed.generatedAt).inHours;
    await notifier.show(
      AppNotification(
        id: staleNotificationId,
        title: 'The job feed is out of date',
        body: 'Last updated $hours hours ago. Check the status screen.',
        channel: NotificationChannelId.system,
        payload: '/status',
      ),
    );
    await store.write(Keys.staleNotified, stamp);
  }

  /// FR-33: ask GitHub once a day whether a newer release exists.
  Future<void> checkForUpdate({bool force = false}) async {
    final DateTime? checked = await store.readTime(Keys.updateCheckedAt);
    if (!force &&
        checked != null &&
        now().difference(checked) < updateCheckInterval) {
      return;
    }
    try {
      final ReleaseInfo? release = await remote.latestRelease();
      await store.writeTime(Keys.updateCheckedAt, now());
      if (release != null && isNewerVersion(release.version, appVersion)) {
        await store.write(Keys.availableUpdate, encodeRelease(release));
      } else {
        await store.remove(Keys.availableUpdate);
      }
    } on Exception {
      // Offline or rate-limited: try again next time.
    }
  }
}

String jobRoute(String jobId) => '/job/${Uri.encodeComponent(jobId)}';

String jobLine(Job job) =>
    job.employer.isEmpty ? job.title : '${job.title} · ${job.employer}';

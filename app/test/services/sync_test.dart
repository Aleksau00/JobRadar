import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/data/database.dart';
import 'package:jobradar/src/data/remote.dart';
import 'package:jobradar/src/data/store.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:jobradar/src/domain/settings.dart';
import 'package:jobradar/src/domain/tracking.dart';
import 'package:jobradar/src/services/notifier.dart';
import 'package:jobradar/src/services/sync.dart';

import '../support/fixtures.dart';

void main() {
  late AppDatabase db;
  late Store store;
  late FakeServer server;
  late FakeNotifier notifier;
  late DateTime now;

  setUp(() {
    db = testDatabase();
    store = Store(db);
    server = FakeServer();
    notifier = FakeNotifier();
    now = noon;
  });
  tearDown(() => db.close());

  Future<String?> run({bool background = true}) => SyncService(
    store: store,
    remote: Remote(server.client),
    notifier: notifier,
    now: () => now,
    appVersion: '0.3.0',
  ).run(background: background);

  /// First start with an empty feed, so later jobs count as new.
  Future<void> baseline() async {
    await run();
    notifier.shown.clear();
  }

  test('the first run only records what is already listed', () async {
    server.jobs = <JsonMap>[jobJson()];
    await run();
    expect(notifier.shown, isEmpty);
    await run();
    expect(notifier.shown, isEmpty);
  });

  test('a new Core job is announced once, with sound', () async {
    await baseline();
    server.jobs = <JsonMap>[jobJson()];
    await run();
    await run();
    final AppNotification sent = notifier.shown.single;
    expect(sent.title, 'Core: Junior Java Developer');
    expect(sent.channel, NotificationChannelId.jobs);
    expect(sent.payload, '/job/helloworld-1');
  });

  test('several new jobs make one summary, loudest first', () async {
    await baseline();
    server.jobs = <JsonMap>[
      jobJson(id: 'a', tier: 'stretch', title: 'Mid developer'),
      jobJson(id: 'b'),
      jobJson(id: 'c', tier: 'list_only'),
    ];
    await run();
    final AppNotification sent = notifier.shown.single;
    expect(sent.title, '2 new jobs');
    expect(sent.body, startsWith('Junior Java Developer'));
    expect(sent.payload, '/');
    expect(sent.channel, NotificationChannelId.jobs);
  });

  test('only silent jobs use the quiet channel', () async {
    await baseline();
    server.jobs = <JsonMap>[jobJson(tier: 'possible')];
    await run();
    expect(notifier.shown.single.channel, NotificationChannelId.quietJobs);
  });

  test('jobs older than 24 hours are left alone', () async {
    await baseline();
    server.jobs = <JsonMap>[
      jobJson(firstSeen: noon.subtract(const Duration(hours: 25))),
    ];
    await run();
    expect(notifier.shown, isEmpty);
  });

  test('a foreground refresh does not notify', () async {
    await baseline();
    server.jobs = <JsonMap>[jobJson()];
    await run(background: false);
    expect(notifier.shown, isEmpty);
  });

  test('night jobs wait for one digest at 07:00', () async {
    await baseline();
    now = DateTime(2026, 12, 12, 23, 30);
    server
      ..generatedAt = now
      ..jobs = <JsonMap>[
        jobJson(id: 'a', firstSeen: now),
        jobJson(id: 'b', firstSeen: now, title: 'QA intern'),
      ];
    await run();
    expect(notifier.shown, isEmpty);

    now = DateTime(2026, 12, 13, 7, 5);
    server.generatedAt = now;
    await run();
    final AppNotification digest = notifier.shown.single;
    expect(digest.title, 'Overnight: 2 new jobs');
    expect(digest.channel, NotificationChannelId.jobs);

    await run();
    expect(notifier.shown, hasLength(1));
  });

  test('switched-off and hidden jobs are not announced', () async {
    await baseline();
    await store.saveSettings(
      const AppSettings(disabledPlaces: <String>{'sabac'}),
    );
    await store.hide(makeJob(id: 'hidden'), HideReason.notInterested, now);
    server.jobs = <JsonMap>[
      jobJson(id: 'hidden'),
      jobJson(id: 'sabac', places: <String>['sabac']),
    ];
    await run();
    expect(notifier.shown, isEmpty);
  });

  test('offline: the cached feed stays and the error is reported', () async {
    server.jobs = <JsonMap>[jobJson()];
    await run();
    server.offline = true;
    final String? error = await run(background: false);
    expect(error, contains('saved copy'));
    expect((await store.feed())!.jobs, hasLength(1));
  });

  group('stale-feed watchdog (FR-31)', () {
    test('notifies once per stale feed', () async {
      server.generatedAt = noon.subtract(const Duration(hours: 4));
      await run();
      await run();
      expect(notifier.shown.single.channel, NotificationChannelId.system);
      expect(notifier.shown.single.body, contains('4 hours'));
    });

    test('says nothing within 3 hours or at night', () async {
      server.generatedAt = noon.subtract(const Duration(hours: 3));
      await run();
      now = DateTime(2026, 12, 13, 2);
      await run();
      expect(notifier.shown, isEmpty);
    });
  });

  group('deadline reminders (FR-32)', () {
    Future<void> track(String deadline, {Stage stage = Stage.saved}) =>
        store.setStage(makeJob(deadline: deadline), stage, now);

    test('two days before, once', () async {
      await track('2026-12-14');
      await run();
      await run();
      expect(notifier.shown.single.title, 'Closes in 2 days');
      expect(notifier.shown.single.channel, NotificationChannelId.deadlines);
    });

    test('not earlier than the offset, not after the deadline', () async {
      await track('2026-12-15');
      await run();
      expect(notifier.shown, isEmpty);
      now = DateTime(2026, 12, 16, 12);
      server.generatedAt = now;
      await run();
      expect(notifier.shown, isEmpty);
    });

    test('not for jobs already applied to', () async {
      await track('2026-12-13', stage: Stage.applied);
      await run();
      expect(notifier.shown, isEmpty);
    });

    test('works offline, but waits for the morning', () async {
      await track('2026-12-14');
      server.offline = true;
      now = DateTime(2026, 12, 12, 23, 30);
      await run();
      expect(notifier.shown, isEmpty);
      now = DateTime(2026, 12, 13, 8);
      await run();
      expect(notifier.shown.single.title, 'Closes tomorrow');
    });

    test('an extended deadline is reminded again', () async {
      await track('2026-12-13');
      await run();
      await store.updateSnapshot(makeJob(deadline: '2026-12-14'));
      await run();
      expect(notifier.shown, hasLength(2));
    });
  });

  test('a change to a tracked job updates the snapshot, quietly', () async {
    await store.setStage(makeJob(), Stage.applied, now);
    server.jobs = <JsonMap>[
      jobJson(title: 'Junior Java Developer (extended)', updated: noon),
    ];
    await run();
    final AppNotification sent = notifier.shown.single;
    expect(sent.title, startsWith('Updated:'));
    expect(sent.channel, NotificationChannelId.quietJobs);
    final TrackedJob tracked = (await store.tracked()).single;
    expect(tracked.job.title, contains('extended'));
    expect(tracked.stage, Stage.applied);
  });

  test('a new release is checked once a day (FR-33)', () async {
    server.releaseTag = 'v0.4.0';
    await run();
    await run();
    expect(server.releaseRequests, 1);
    final ReleaseInfo? update = decodeRelease(
      await store.read(Keys.availableUpdate),
    );
    expect(update?.version, 'v0.4.0');
    expect(update?.url, endsWith('.apk'));

    server.releaseTag = 'v0.3.0';
    now = now.add(const Duration(days: 1));
    await run();
    expect(await store.read(Keys.availableUpdate), isNull);
  });

  test('pipeline stages keep their first date and the notes', () async {
    await store.setStage(makeJob(), Stage.saved, noon);
    await store.setNotes('helloworld-1', 'call them');
    final DateTime later = noon.add(const Duration(days: 2));
    await store.setStage(makeJob(), Stage.interview, later);
    final TrackedJob tracked = (await store.tracked()).single;
    expect(tracked.stageDates[Stage.saved], noon);
    expect(tracked.stageDates[Stage.interview], later);
    expect(tracked.notes, 'call them');
  });

  test('monthly precision: sound alerts and those not relevant', () async {
    await store.markShown('a', 'sound', noon);
    await store.markShown('b', 'sound', noon);
    await store.markShown('c', 'silent', noon);
    await store.markShown('old', 'sound', DateTime(2026, 11, 30));
    await store.hide(makeJob(id: 'a'), HideReason.notRelevant, noon);
    await store.hide(makeJob(id: 'c'), HideReason.notRelevant, noon);
    final MonthStats stats = await store.monthStats(noon);
    expect(stats.soundAlerts, 2);
    expect(stats.notRelevant, 1);
  });

  test('notification ids are stable', () {
    expect(stableId('reminder:a'), stableId('reminder:a'));
    expect(stableId('reminder:a'), isNot(stableId('reminder:b')));
  });
}

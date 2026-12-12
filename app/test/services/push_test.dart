import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/data/database.dart';
import 'package:jobradar/src/data/remote.dart';
import 'package:jobradar/src/data/store.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:jobradar/src/domain/settings.dart';
import 'package:jobradar/src/services/notifier.dart';
import 'package:jobradar/src/services/push.dart';
import 'package:jobradar/src/services/sync.dart';

import '../support/fixtures.dart';

Map<String, Object?> jobMessage(JsonMap job, {String run = 'run-1'}) =>
    <String, Object?>{'type': 'job', 'run': run, 'job': jsonEncode(job)};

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

  SyncService sync() => SyncService(
    store: store,
    remote: Remote(server.client),
    notifier: notifier,
    now: () => now,
    appVersion: '1.0.0',
  );

  Future<void> push(Map<String, Object?> data) => PushHandler(
    store: store,
    notifier: notifier,
    sync: sync(),
    now: () => now,
  ).handle(data);

  test(
    'a pushed job is shown once and can be opened before the feed',
    () async {
      await push(jobMessage(jobJson()));
      await push(jobMessage(jobJson()));

      final AppNotification sent = notifier.shown.single;
      expect(sent.title, 'Core: Junior Java Developer');
      expect(sent.body, 'Junior Java Developer · Acme');
      expect(sent.channel, NotificationChannelId.jobs);
      expect(sent.payload, '/job/helloworld-1');
      expect(await store.read(Keys.pushedJob('helloworld-1')), isNotNull);
      expect(await store.readTime(Keys.lastPushAt), noon);
    },
  );

  test('the background check does not announce a pushed job again', () async {
    await sync().run(background: true); // first start: baseline
    server.jobs = <JsonMap>[jobJson()];
    await push(jobMessage(jobJson()));
    await sync().run(background: true);

    expect(notifier.shown, hasLength(1));
    // Once the feed has the job, the copy from the push is dropped.
    expect(await store.read(Keys.pushedJob('helloworld-1')), isNull);
  });

  test('other tiers are silent', () async {
    await push(jobMessage(jobJson(tier: 'stretch')));
    expect(notifier.shown.single.channel, NotificationChannelId.quietJobs);
  });

  test('a switched-off place gives no notification', () async {
    await store.saveSettings(
      const AppSettings(disabledPlaces: <String>{'novi-sad'}),
    );
    await push(jobMessage(jobJson()));
    expect(notifier.shown, isEmpty);
  });

  test('during quiet hours the job waits for the digest', () async {
    now = DateTime(2026, 12, 12, 2);
    await push(jobMessage(jobJson(firstSeen: now)));
    expect(notifier.shown, isEmpty);
    expect((await store.held()).single.jobId, 'helloworld-1');

    now = DateTime(2026, 12, 12, 12);
    await sync().run(background: true);
    expect(notifier.shown.single.title, 'Overnight: 1 new job');
  });

  test('more than three jobs of a run collapse under a summary', () async {
    for (int i = 1; i <= 4; i++) {
      await push(jobMessage(jobJson(id: 'helloworld-$i')));
      expect(notifier.shown.where((n) => n.groupSummary), hasLength(i ~/ 4));
    }
    await push(jobMessage(jobJson(id: 'helloworld-9'), run: 'run-2'));

    final AppNotification summary = notifier.shown.singleWhere(
      (n) => n.groupSummary,
    );
    expect(summary.title, '4 new jobs');
    expect(summary.groupKey, 'run:run-1');
    expect(notifier.shown.last.groupKey, 'run:run-2');
  });

  test('a System message is shown, silently at night', () async {
    const Map<String, Object?> message = <String, Object?>{
      'type': 'system',
      'title': 'nsz is failing',
      'body': 'HTTP 503',
    };
    await push(message);
    now = DateTime(2026, 12, 12, 2);
    await push(message);

    expect(notifier.shown.first.title, 'System: nsz is failing');
    expect(notifier.shown.first.channel, NotificationChannelId.system);
    expect(notifier.shown.first.payload, '/status');
    expect(notifier.shown.last.channel, NotificationChannelId.quietJobs);
  });

  test('messages that cannot be read are ignored', () async {
    await push(<String, Object?>{'type': 'job', 'job': 'not json'});
    await push(<String, Object?>{'type': 'job'});
    await push(<String, Object?>{'type': 'system', 'title': 'no body'});
    await push(<String, Object?>{'type': 'something new'});
    expect(notifier.shown, isEmpty);
  });
}

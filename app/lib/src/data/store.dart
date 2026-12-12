/// Typed access to the database: the rest of the app never touches tables or JSON columns.
library;

import 'dart:async';
import 'dart:convert';

import 'package:drift/drift.dart';

import '../domain/job.dart';
import '../domain/settings.dart';
import '../domain/tracking.dart';
import 'database.dart';

/// Keys of the key-value table.
abstract final class Keys {
  static const String settings = 'settings';
  static const String feed = 'feed';
  static const String meta = 'meta';
  static const String feedFetchedAt = 'feed_fetched_at';
  static const String fetchError = 'fetch_error';
  static const String baselineDone = 'baseline_done';
  static const String lastVisit = 'last_visit';
  static const String lastBackgroundRun = 'last_background_run';
  static const String staleNotified = 'stale_notified_for';
  static const String updateCheckedAt = 'update_checked_at';
  static const String availableUpdate = 'available_update';

  static const String pushSubscribedAt = 'push_subscribed_at';
  static const String lastPushAt = 'last_push_at';

  static String reminded(String jobId) => 'reminded:$jobId';

  /// The job as a push carried it, until the feed lists it.
  static String pushedJob(String jobId) => 'pushed_job:$jobId';
}

/// A job held during quiet hours.
class HeldJob {
  const HeldJob({
    required this.jobId,
    required this.title,
    required this.mode,
    required this.heldAt,
  });

  final String jobId;
  final String title;
  final AlertMode mode;
  final DateTime heldAt;
}

/// The precision metric of prd.md §14, for one calendar month.
class MonthStats {
  const MonthStats({required this.soundAlerts, required this.notRelevant});

  final int soundAlerts;
  final int notRelevant;
}

class Store {
  Store(this.db);

  final AppDatabase db;

  // ---- key-value -----------------------------------------------------------------------------

  Future<String?> read(String key) async {
    final KeyValueRow? row = await (db.select(
      db.keyValueRows,
    )..where((t) => t.key.equals(key))).getSingleOrNull();
    return row?.value;
  }

  Stream<String?> watch(String key) =>
      (db.select(db.keyValueRows)..where((t) => t.key.equals(key)))
          .watchSingleOrNull()
          .map((KeyValueRow? row) => row?.value)
          .distinct();

  Future<void> write(String key, String value) => db
      .into(db.keyValueRows)
      .insertOnConflictUpdate(
        KeyValueRowsCompanion.insert(key: key, value: value),
      );

  Future<void> remove(String key) async {
    await (db.delete(db.keyValueRows)..where((t) => t.key.equals(key))).go();
  }

  Future<void> removePushedJobs(Iterable<String> jobIds) async {
    await (db.delete(
      db.keyValueRows,
    )..where((t) => t.key.isIn(jobIds.map(Keys.pushedJob)))).go();
  }

  Future<DateTime?> readTime(String key) async =>
      DateTime.tryParse(await read(key) ?? '')?.toLocal();

  Future<void> writeTime(String key, DateTime time) =>
      write(key, time.toIso8601String());

  // ---- settings ------------------------------------------------------------------------------

  static AppSettings _decodeSettings(String? raw) =>
      raw == null ? const AppSettings() : AppSettings.fromJson(jsonDecode(raw));

  Future<AppSettings> settings() async =>
      _decodeSettings(await read(Keys.settings));

  Stream<AppSettings> watchSettings() =>
      watch(Keys.settings).map(_decodeSettings);

  Future<void> saveSettings(AppSettings settings) =>
      write(Keys.settings, jsonEncode(settings.toJson()));

  // ---- cached feed ---------------------------------------------------------------------------

  static Feed? _decodeFeed(String? raw) =>
      raw == null ? null : Feed.fromJson(jsonDecode(raw));

  static FeedMeta? _decodeMeta(String? raw) =>
      raw == null ? null : FeedMeta.fromJson(jsonDecode(raw));

  Future<Feed?> feed() async => _decodeFeed(await read(Keys.feed));

  Stream<Feed?> watchFeed() => watch(Keys.feed).map(_decodeFeed);

  Stream<FeedMeta?> watchMeta() => watch(Keys.meta).map(_decodeMeta);

  // ---- pipeline ------------------------------------------------------------------------------

  static TrackedJob? _tracked(TrackedRow row) {
    final Job? job = Job.tryParse(jsonDecode(row.snapshotJson));
    if (job == null) {
      return null;
    }
    final Object? dates = jsonDecode(row.stageDatesJson);
    return TrackedJob(
      job: job,
      stage: Stage.values.asNameMap()[row.stage] ?? Stage.saved,
      stageDates: <Stage, DateTime>{
        if (dates is Map<String, Object?>)
          for (final Stage stage in Stage.values)
            if (dates[stage.name] case final String text)
              stage: DateTime.parse(text),
      },
      notes: row.notes,
    );
  }

  static List<TrackedJob> _trackedList(List<TrackedRow> rows) =>
      rows.map(_tracked).whereType<TrackedJob>().toList();

  Future<List<TrackedJob>> tracked() async =>
      _trackedList(await db.select(db.trackedRows).get());

  Stream<List<TrackedJob>> watchTracked() =>
      db.select(db.trackedRows).watch().map(_trackedList);

  Future<TrackedJob?> trackedById(String jobId) async {
    final TrackedRow? row = await (db.select(
      db.trackedRows,
    )..where((t) => t.jobId.equals(jobId))).getSingleOrNull();
    return row == null ? null : _tracked(row);
  }

  /// Saves [job] or moves it to [stage]. Every stage keeps the date it was first reached.
  Future<void> setStage(Job job, Stage stage, DateTime now) =>
      db.transaction(() async {
        final TrackedJob? old = await trackedById(job.id);
        final Map<Stage, DateTime> dates = <Stage, DateTime>{
          Stage.saved: now,
          ...?old?.stageDates,
        };
        dates.putIfAbsent(stage, () => now);
        await db
            .into(db.trackedRows)
            .insertOnConflictUpdate(
              TrackedRowsCompanion.insert(
                jobId: job.id,
                snapshotJson: jsonEncode(job.raw),
                stage: stage.name,
                stageDatesJson: jsonEncode(<String, String>{
                  for (final MapEntry<Stage, DateTime> e in dates.entries)
                    e.key.name: e.value.toIso8601String(),
                }),
                notes: Value<String>(old?.notes ?? ''),
              ),
            );
      });

  Future<void> setNotes(String jobId, String notes) async {
    await (db.update(db.trackedRows)..where((t) => t.jobId.equals(jobId)))
        .write(TrackedRowsCompanion(notes: Value<String>(notes)));
  }

  Future<void> updateSnapshot(Job job) async {
    await (db.update(
      db.trackedRows,
    )..where((t) => t.jobId.equals(job.id))).write(
      TrackedRowsCompanion(snapshotJson: Value<String>(jsonEncode(job.raw))),
    );
  }

  Future<void> untrack(String jobId) async {
    await (db.delete(db.trackedRows)..where((t) => t.jobId.equals(jobId))).go();
  }

  // ---- hidden jobs ---------------------------------------------------------------------------

  static HiddenJobs _hiddenSet(List<HiddenRow> rows) => HiddenJobs(
    ids: <String>{for (final HiddenRow row in rows) row.jobId},
    sourceKeys: <String>{
      for (final HiddenRow row in rows)
        if (jsonDecode(row.sourceKeysJson) case final List<Object?> keys)
          ...keys.whereType<String>(),
    },
  );

  Future<HiddenJobs> hidden() async =>
      _hiddenSet(await db.select(db.hiddenRows).get());

  Stream<HiddenJobs> watchHidden() =>
      db.select(db.hiddenRows).watch().map(_hiddenSet);

  Future<void> hide(Job job, HideReason reason, DateTime now) => db
      .into(db.hiddenRows)
      .insertOnConflictUpdate(
        HiddenRowsCompanion.insert(
          jobId: job.id,
          sourceKeysJson: jsonEncode(<String>[
            for (final SourceRef s in job.sources) s.key,
          ]),
          reason: reason.wire,
          hiddenAt: now,
        ),
      );

  Future<void> unhide(String jobId) async {
    await (db.delete(db.hiddenRows)..where((t) => t.jobId.equals(jobId))).go();
  }

  Future<void> unhideAll() async {
    await db.delete(db.hiddenRows).go();
  }

  // ---- notifications -------------------------------------------------------------------------

  Future<Set<String>> shownIds() async => <String>{
    for (final ShownRow row in await db.select(db.shownRows).get()) row.jobId,
  };

  /// Records that the phone showed (or saw) a job. The first record wins.
  Future<void> markShown(String jobId, String mode, DateTime now) => db
      .into(db.shownRows)
      .insert(
        ShownRowsCompanion.insert(jobId: jobId, mode: mode, shownAt: now),
        mode: InsertMode.insertOrIgnore,
      );

  /// Like [markShown], but says whether this call was the first. Two isolates can handle the
  /// same job at once; only the one that claims it may notify.
  Future<bool> claim(String jobId, String mode, DateTime now) async {
    final ShownRow? row = await db
        .into(db.shownRows)
        .insertReturningOrNull(
          ShownRowsCompanion.insert(jobId: jobId, mode: mode, shownAt: now),
          mode: InsertMode.insertOrIgnore,
        );
    return row != null;
  }

  Future<void> hold(HeldJob job) => db
      .into(db.heldRows)
      .insert(
        HeldRowsCompanion.insert(
          jobId: job.jobId,
          title: job.title,
          mode: job.mode.name,
          heldAt: job.heldAt,
        ),
        mode: InsertMode.insertOrIgnore,
      );

  Future<List<HeldJob>> held() async => <HeldJob>[
    for (final HeldRow row in await (db.select(
      db.heldRows,
    )..orderBy([(t) => OrderingTerm.asc(t.heldAt)])).get())
      HeldJob(
        jobId: row.jobId,
        title: row.title,
        mode: AlertMode.values.asNameMap()[row.mode] ?? AlertMode.silent,
        heldAt: row.heldAt,
      ),
  ];

  Future<void> clearHeld() async {
    await db.delete(db.heldRows).go();
  }

  Future<MonthStats> monthStats(DateTime now) async {
    final DateTime start = DateTime(now.year, now.month);
    final List<ShownRow> sound =
        await (db.select(db.shownRows)..where(
              (t) =>
                  t.mode.equals(AlertMode.sound.name) &
                  t.shownAt.isBiggerOrEqualValue(start),
            ))
            .get();
    final Set<String> soundIds = <String>{for (final row in sound) row.jobId};
    final List<HiddenRow> rejected = await (db.select(
      db.hiddenRows,
    )..where((t) => t.reason.equals(HideReason.notRelevant.wire))).get();
    return MonthStats(
      soundAlerts: soundIds.length,
      notRelevant: rejected.where((r) => soundIds.contains(r.jobId)).length,
    );
  }
}

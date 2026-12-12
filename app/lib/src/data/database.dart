/// Local storage (prd.md §10.5). Everything personal stays on the phone (NFR-8).
library;

import 'package:drift/drift.dart';
import 'package:drift_flutter/drift_flutter.dart';

part 'database.g.dart';

class TrackedRows extends Table {
  TextColumn get jobId => text()();
  TextColumn get snapshotJson => text()();
  TextColumn get stage => text()();
  TextColumn get stageDatesJson => text()();
  TextColumn get notes => text().withDefault(const Constant(''))();

  @override
  Set<Column<Object>> get primaryKey => <Column<Object>>{jobId};
}

class HiddenRows extends Table {
  TextColumn get jobId => text()();

  /// JSON list of `source:source_id`, so a re-merged job with a new id stays hidden.
  TextColumn get sourceKeysJson => text()();
  TextColumn get reason => text()();
  DateTimeColumn get hiddenAt => dateTime()();

  @override
  Set<Column<Object>> get primaryKey => <Column<Object>>{jobId};
}

class ShownRows extends Table {
  TextColumn get jobId => text()();

  /// `sound`, `silent`, `seen` (opened in the app) or `baseline` (present at first start).
  TextColumn get mode => text()();
  DateTimeColumn get shownAt => dateTime()();

  @override
  Set<Column<Object>> get primaryKey => <Column<Object>>{jobId};
}

class HeldRows extends Table {
  TextColumn get jobId => text()();
  TextColumn get title => text()();
  TextColumn get mode => text()();
  DateTimeColumn get heldAt => dateTime()();

  @override
  Set<Column<Object>> get primaryKey => <Column<Object>>{jobId};
}

/// Settings, the cached feed and small bits of state.
class KeyValueRows extends Table {
  TextColumn get key => text()();
  TextColumn get value => text()();

  @override
  Set<Column<Object>> get primaryKey => <Column<Object>>{key};
}

@DriftDatabase(
  tables: <Type>[TrackedRows, HiddenRows, ShownRows, HeldRows, KeyValueRows],
)
class AppDatabase extends _$AppDatabase {
  AppDatabase(super.executor);

  /// The database file, shared between the UI and the background worker.
  AppDatabase.onDevice()
    : super(
        driftDatabase(
          name: 'jobradar',
          native: const DriftNativeOptions(shareAcrossIsolates: true),
        ),
      );

  @override
  int get schemaVersion => 1;
}

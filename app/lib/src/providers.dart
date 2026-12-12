/// Riverpod providers. A provider is a lazily created, app-wide value that widgets `watch`; it
/// plays the role of a DI container plus observable state. Tests override the first block.
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

import 'data/database.dart';
import 'data/remote.dart';
import 'data/store.dart';
import 'domain/job.dart';
import 'domain/sections.dart';
import 'domain/settings.dart';
import 'domain/tracking.dart';
import 'domain/version.dart';
import 'services/notifier.dart' as notifications;
import 'services/platform.dart';
import 'services/sync.dart';

// ---- replaced in main() and in tests -----------------------------------------------------------

final databaseProvider = Provider<AppDatabase>(
  (Ref ref) => throw StateError('databaseProvider must be overridden'),
);
final notifierProvider = Provider<notifications.Notifier>(
  (Ref ref) => throw StateError('notifierProvider must be overridden'),
);
final appVersionProvider = Provider<String>(
  (Ref ref) => throw StateError('appVersionProvider must be overridden'),
);
final permissionRequestProvider = Provider<Future<bool> Function()>(
  (Ref ref) =>
      () async => true,
);
final httpClientProvider = Provider<http.Client>((Ref ref) {
  final http.Client client = http.Client();
  ref.onDispose(client.close);
  return client;
});
final platformProvider = Provider<PlatformActions>(
  (Ref ref) => const DevicePlatformActions(),
);
final clockProvider = Provider<DateTime Function()>((Ref ref) => DateTime.now);

// ---- services ----------------------------------------------------------------------------------

final storeProvider = Provider<Store>(
  (Ref ref) => Store(ref.watch(databaseProvider)),
);

final syncProvider = Provider<SyncService>(
  (Ref ref) => SyncService(
    store: ref.watch(storeProvider),
    remote: Remote(ref.watch(httpClientProvider)),
    notifier: ref.watch(notifierProvider),
    now: ref.watch(clockProvider),
    appVersion: ref.watch(appVersionProvider),
  ),
);

// ---- stored data, updating live ----------------------------------------------------------------

final settingsProvider = StreamProvider<AppSettings>(
  (Ref ref) => ref.watch(storeProvider).watchSettings(),
);
final feedProvider = StreamProvider<Feed?>(
  (Ref ref) => ref.watch(storeProvider).watchFeed(),
);
final metaProvider = StreamProvider<FeedMeta?>(
  (Ref ref) => ref.watch(storeProvider).watchMeta(),
);
final trackedProvider = StreamProvider<List<TrackedJob>>(
  (Ref ref) => ref.watch(storeProvider).watchTracked(),
);
final hiddenProvider = StreamProvider<HiddenJobs>(
  (Ref ref) => ref.watch(storeProvider).watchHidden(),
);
final storedValueProvider = StreamProvider.family<String?, String>(
  (Ref ref, String key) => ref.watch(storeProvider).watch(key),
);

/// A release newer than the running app, if the daily check found one. The record can be older
/// than the last install, hence the comparison here.
final updateProvider = Provider<ReleaseInfo?>((Ref ref) {
  final ReleaseInfo? release = decodeRelease(
    ref.watch(storedValueProvider(Keys.availableUpdate)).value,
  );
  return release != null &&
          isNewerVersion(release.version, ref.watch(appVersionProvider))
      ? release
      : null;
});

/// The settings, or the defaults while they are still loading.
final currentSettingsProvider = Provider<AppSettings>(
  (Ref ref) => ref.watch(settingsProvider).value ?? const AppSettings(),
);

// ---- UI state ----------------------------------------------------------------------------------

class RefreshController extends Notifier<bool> {
  @override
  bool build() => false;

  /// Returns the error message, if the feed could not be fetched.
  Future<String?> refresh() async {
    if (state) {
      return null;
    }
    state = true;
    try {
      return await ref.read(syncProvider).run(background: false);
    } finally {
      state = false;
    }
  }
}

/// True while a refresh is running.
final refreshProvider = NotifierProvider<RefreshController, bool>(
  RefreshController.new,
);

class FilterController extends Notifier<JobFilter> {
  @override
  JobFilter build() => const JobFilter();

  void set(JobFilter filter) => state = filter;
}

final filterProvider = NotifierProvider<FilterController, JobFilter>(
  FilterController.new,
);

/// Jobs first seen after this moment are *New since last visit*. It is read once per visit, so
/// the section does not empty itself while you are looking at it.
class LastVisitController extends Notifier<DateTime> {
  @override
  DateTime build() =>
      ref.read(clockProvider)().subtract(const Duration(hours: 24));

  Future<void> startVisit() async {
    final Store store = ref.read(storeProvider);
    final DateTime? previous = await store.readTime(Keys.lastVisit);
    if (previous != null) {
      state = previous;
    }
    await store.writeTime(Keys.lastVisit, ref.read(clockProvider)());
  }
}

final lastVisitProvider = NotifierProvider<LastVisitController, DateTime>(
  LastVisitController.new,
);

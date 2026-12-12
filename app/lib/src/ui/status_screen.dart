/// Whether the system works: feed age, per-source health, this month's precision (FR-35).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../data/remote.dart';
import '../data/store.dart';
import '../domain/job.dart';
import '../providers.dart';
import '../services/sync.dart';
import 'format.dart';
import 'widgets.dart';

final monthStatsProvider = FutureProvider.autoDispose<MonthStats>((Ref ref) {
  // Recount when something is hidden while the screen is open.
  ref.watch(hiddenProvider);
  return ref.watch(storeProvider).monthStats(ref.watch(clockProvider)());
});

class StatusScreen extends ConsumerWidget {
  const StatusScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final DateTime now = ref.watch(clockProvider)();
    final Feed? feed = ref.watch(feedProvider).value;
    final FeedMeta? meta = ref.watch(metaProvider).value;
    final MonthStats? stats = ref.watch(monthStatsProvider).value;
    final ReleaseInfo? update = ref.watch(updateProvider);
    final String? error = ref.watch(storedValueProvider(Keys.fetchError)).value;

    String stored(String key, String never) {
      final DateTime? time = DateTime.tryParse(
        ref.watch(storedValueProvider(key)).value ?? '',
      );
      return time == null ? never : formatAge(time, now);
    }

    return Scaffold(
      appBar: AppBar(title: const Text('Status')),
      body: ListView(
        padding: const EdgeInsets.only(bottom: 32),
        children: <Widget>[
          if (error != null) NoticeCard(icon: Icons.cloud_off, text: error),
          const SectionHeader('Feed'),
          ListTile(
            leading: Icon(
              feed != null && !isStale(feed, now)
                  ? Icons.check_circle_outline
                  : Icons.warning_amber,
            ),
            title: const Text('Last scraper run'),
            subtitle: Text(
              feed == null
                  ? 'Unknown'
                  : '${formatDateTime(feed.generatedAt)} '
                        '(${formatAge(feed.generatedAt, now)})',
            ),
            trailing: meta?.runUrl == null
                ? null
                : IconButton(
                    tooltip: 'Open the run on GitHub',
                    icon: const Icon(Icons.open_in_new),
                    onPressed: () =>
                        ref.read(platformProvider).openExternal(meta!.runUrl!),
                  ),
          ),
          ListTile(
            title: const Text('Last download'),
            subtitle: Text(stored(Keys.feedFetchedAt, 'Never')),
          ),
          ListTile(
            title: const Text('Last background check'),
            subtitle: Text(
              stored(Keys.lastBackgroundRun, 'Not yet (it runs about hourly)'),
            ),
          ),
          ListTile(
            title: const Text('Push alerts'),
            subtitle: Text(
              ref.watch(storedValueProvider(Keys.pushSubscribedAt)).value ==
                      null
                  ? 'Not connected'
                  : 'Connected. Last message: '
                        '${stored(Keys.lastPushAt, 'none yet')}',
            ),
          ),
          ListTile(
            title: const Text('Jobs in the feed'),
            subtitle: Text('${feed?.jobs.length ?? 0}'),
          ),
          const SectionHeader('This month'),
          ListTile(
            title: const Text('Sound alerts'),
            trailing: Text('${stats?.soundAlerts ?? 0}'),
          ),
          ListTile(
            title: const Text('Of those, hidden as not relevant'),
            trailing: Text('${stats?.notRelevant ?? 0}'),
          ),
          const SectionHeader('Sources'),
          if (meta == null)
            const EmptyMessage('No source information yet.')
          else
            for (final SourceHealth source in meta.sources)
              ListTile(
                leading: Icon(
                  source.consecutiveFailures == 0
                      ? Icons.check_circle_outline
                      : Icons.error_outline,
                  color: source.consecutiveFailures == 0
                      ? null
                      : Theme.of(context).colorScheme.error,
                  semanticLabel: source.consecutiveFailures == 0
                      ? 'Working'
                      : 'Failing',
                ),
                title: Text(source.name),
                subtitle: Text(
                  <String>[
                    '${source.itemsFound} items',
                    source.lastSuccessAt == null
                        ? 'never succeeded'
                        : 'last success '
                              '${formatAge(source.lastSuccessAt!, now)}',
                    if (source.consecutiveFailures > 0)
                      '${source.consecutiveFailures} failures: '
                          '${source.lastError ?? 'unknown error'}',
                  ].join(' · '),
                ),
              ),
          const SectionHeader('App'),
          ListTile(
            title: Text('Version ${ref.watch(appVersionProvider)}'),
            subtitle: Text(
              update == null
                  ? 'No newer release found'
                  : 'Version ${update.version} is available',
            ),
            trailing: TextButton(
              onPressed: () async {
                if (update != null) {
                  await ref.read(platformProvider).openExternal(update.url);
                } else {
                  await ref.read(syncProvider).checkForUpdate(force: true);
                }
              },
              child: Text(update == null ? 'Check' : 'Download'),
            ),
          ),
        ],
      ),
    );
  }
}

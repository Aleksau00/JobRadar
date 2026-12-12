/// Home: *New since last visit*, *Closing soon* and *All open*, with chips and search (FR-24).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../data/remote.dart';
import '../data/store.dart';
import '../domain/job.dart';
import '../domain/sections.dart';
import '../domain/settings.dart';
import '../domain/tracking.dart';
import '../domain/version.dart';
import '../providers.dart';
import '../services/sync.dart';
import 'format.dart';
import 'widgets.dart';

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  late final TextEditingController _search;

  @override
  void initState() {
    super.initState();
    _search = TextEditingController(text: ref.read(filterProvider).query);
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final AsyncValue<Feed?> feed = ref.watch(feedProvider);
    final JobFilter filter = ref.watch(filterProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('JobRadar'),
        actions: <Widget>[
          IconButton(
            tooltip: 'Pipeline',
            icon: const Icon(Icons.checklist),
            onPressed: () => context.push('/pipeline'),
          ),
          IconButton(
            tooltip: 'Status',
            icon: const Icon(Icons.monitor_heart_outlined),
            onPressed: () => context.push('/status'),
          ),
          IconButton(
            tooltip: 'Settings',
            icon: const Icon(Icons.settings_outlined),
            onPressed: () => context.push('/settings'),
          ),
        ],
        bottom: ref.watch(refreshProvider)
            ? const PreferredSize(
                preferredSize: Size.fromHeight(2),
                child: LinearProgressIndicator(minHeight: 2),
              )
            : null,
      ),
      body: RefreshIndicator(
        onRefresh: () => ref.read(refreshProvider.notifier).refresh(),
        child: _list(context, feed.value, filter),
      ),
    );
  }

  Widget _list(BuildContext context, Feed? feed, JobFilter filter) {
    final DateTime now = ref.watch(clockProvider)();
    final AppSettings settings = ref.watch(currentSettingsProvider);
    final HiddenJobs hidden =
        ref.watch(hiddenProvider).value ?? const HiddenJobs();
    final Set<String> applied = <String>{
      for (final TrackedJob t
          in ref.watch(trackedProvider).value ?? <TrackedJob>[])
        if (t.hasApplied) t.job.id,
    };
    final HomeSections sections = buildSections(
      jobs: feed?.jobs ?? const <Job>[],
      filter: filter,
      stack: settings.stackTags,
      now: now,
      lastVisit: ref.watch(lastVisitProvider),
      isHidden: hidden.contains,
      isApplied: (Job job) => applied.contains(job.id),
    );

    // A flat list of rows; `ListView.builder` only builds the visible ones.
    final List<Widget Function()> rows = <Widget Function()>[
      ..._notices(feed, now).map(
        (Widget w) =>
            () => w,
      ),
      () => _searchField(filter),
      () => _FilterBar(filter),
    ];
    void section(String title, List<Job> jobs) {
      if (jobs.isEmpty) {
        return;
      }
      rows.add(() => SectionHeader('$title (${jobs.length})'));
      rows.addAll(
        jobs.map(
          (Job job) =>
              () => JobCard(job, key: ValueKey<String>('$title:${job.id}')),
        ),
      );
    }

    section('New since last visit', sections.newSinceLastVisit);
    section('Closing soon', sections.closingSoon);
    section('All open', sections.allOpen);
    if (sections.isEmpty) {
      rows.add(
        () => EmptyMessage(
          feed == null
              ? 'No jobs saved yet. Pull down to load the feed.'
              : 'No open jobs match these filters.',
        ),
      );
    }
    return ListView.builder(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.only(bottom: 24),
      itemCount: rows.length,
      itemBuilder: (BuildContext context, int index) => rows[index](),
    );
  }

  List<Widget> _notices(Feed? feed, DateTime now) {
    final ReleaseInfo? update = ref.watch(updateProvider);
    final String? error = ref.watch(storedValueProvider(Keys.fetchError)).value;
    return <Widget>[
      if (update != null &&
          isNewerVersion(update.version, ref.watch(appVersionProvider)))
        NoticeCard(
          icon: Icons.system_update,
          text: 'Version ${update.version} is available.',
          actionLabel: 'Download',
          onAction: () => ref.read(platformProvider).openExternal(update.url),
        ),
      if (feed != null && isStale(feed, now))
        NoticeCard(
          icon: Icons.warning_amber,
          text:
              'The feed is out of date (updated ${formatAge(feed.generatedAt, now)}).',
          actionLabel: 'Status',
          onAction: () => context.push('/status'),
        ),
      if (error != null) NoticeCard(icon: Icons.cloud_off, text: error),
    ];
  }

  Widget _searchField(JobFilter filter) => Padding(
    padding: const EdgeInsets.fromLTRB(12, 12, 12, 4),
    child: TextField(
      controller: _search,
      textInputAction: TextInputAction.search,
      decoration: InputDecoration(
        hintText: 'Search title, employer or technology',
        prefixIcon: const Icon(Icons.search),
        border: const OutlineInputBorder(),
        isDense: true,
        suffixIcon: filter.query.isEmpty
            ? null
            : IconButton(
                tooltip: 'Clear search',
                icon: const Icon(Icons.clear),
                onPressed: () {
                  _search.clear();
                  _set(filter.copyWith(query: ''));
                },
              ),
      ),
      onChanged: (String text) => _set(filter.copyWith(query: text)),
    ),
  );

  void _set(JobFilter filter) => ref.read(filterProvider.notifier).set(filter);
}

class _FilterBar extends ConsumerWidget {
  const _FilterBar(this.filter);

  final JobFilter filter;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    void set(JobFilter next) => ref.read(filterProvider.notifier).set(next);
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: 12),
      child: Row(
        spacing: 8,
        children: <Widget>[
          _MenuChip<String>(
            label: 'Place',
            options: placeLabels,
            selected: filter.places,
            onChanged: (Set<String> v) => set(filter.copyWith(places: v)),
          ),
          _MenuChip<JobCategory>(
            label: 'Job type',
            options: <JobCategory, String>{
              for (final c in JobCategory.values) c: c.label,
            },
            selected: filter.categories,
            onChanged: (Set<JobCategory> v) =>
                set(filter.copyWith(categories: v)),
          ),
          _MenuChip<Tier>(
            label: 'Tier',
            options: <Tier, String>{for (final t in Tier.values) t: t.label},
            selected: filter.tiers,
            onChanged: (Set<Tier> v) => set(filter.copyWith(tiers: v)),
          ),
          _MenuChip<Sector>(
            label: 'Sector',
            options: <Sector, String>{
              for (final s in Sector.values) s: s.label,
            },
            selected: filter.sectors,
            onChanged: (Set<Sector> v) => set(filter.copyWith(sectors: v)),
          ),
          _MenuChip<OpportunityType>(
            label: 'Opportunity',
            options: <OpportunityType, String>{
              for (final o in OpportunityType.values) o: o.label,
            },
            selected: filter.types,
            onChanged: (Set<OpportunityType> v) =>
                set(filter.copyWith(types: v)),
          ),
          FilterChip(
            label: const Text('Show all'),
            tooltip: 'Include list-only jobs',
            selected: filter.showAll,
            onSelected: (bool on) => set(filter.copyWith(showAll: on)),
          ),
        ],
      ),
    );
  }
}

/// A chip that opens a checklist in a bottom sheet.
class _MenuChip<T> extends StatelessWidget {
  const _MenuChip({
    required this.label,
    required this.options,
    required this.selected,
    required this.onChanged,
  });

  final String label;
  final Map<T, String> options;
  final Set<T> selected;
  final ValueChanged<Set<T>> onChanged;

  @override
  Widget build(BuildContext context) => FilterChip(
    label: Text(selected.isEmpty ? label : '$label (${selected.length})'),
    selected: selected.isNotEmpty,
    onSelected: (_) => _open(context),
  );

  Future<void> _open(BuildContext context) async {
    final Set<T> current = Set<T>.of(selected);
    await showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (BuildContext context) => StatefulBuilder(
        builder: (BuildContext context, StateSetter setSheet) => SafeArea(
          child: ConstrainedBox(
            constraints: BoxConstraints(
              maxHeight: MediaQuery.sizeOf(context).height * 0.7,
            ),
            child: ListView(
              shrinkWrap: true,
              children: <Widget>[
                SectionHeader(label),
                for (final MapEntry<T, String> option in options.entries)
                  CheckboxListTile(
                    title: Text(option.value),
                    value: current.contains(option.key),
                    onChanged: (bool? on) {
                      setSheet(() {
                        on ?? false
                            ? current.add(option.key)
                            : current.remove(option.key);
                      });
                      onChanged(Set<T>.of(current));
                    },
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

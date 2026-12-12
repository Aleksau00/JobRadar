/// Tracked applications grouped by stage (FR-26).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../domain/settings.dart';
import '../domain/tracking.dart';
import '../providers.dart';
import '../services/sync.dart';
import 'format.dart';
import 'widgets.dart';

class PipelineScreen extends ConsumerWidget {
  const PipelineScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final List<TrackedJob> tracked =
        ref.watch(trackedProvider).value ?? <TrackedJob>[];
    final AppSettings settings = ref.watch(currentSettingsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Pipeline')),
      body: tracked.isEmpty
          ? const EmptyMessage(
              'Nothing tracked yet. Open a job and tap Save or Applied.',
            )
          : ListView(
              children: <Widget>[
                for (final Stage stage in Stage.values)
                  ..._stage(
                    context,
                    stage,
                    tracked.where((TrackedJob t) => t.stage == stage).toList(),
                    settings,
                  ),
              ],
            ),
    );
  }

  List<Widget> _stage(
    BuildContext context,
    Stage stage,
    List<TrackedJob> jobs,
    AppSettings settings,
  ) => <Widget>[
    if (jobs.isNotEmpty) SectionHeader('${stage.label} (${jobs.length})'),
    for (final TrackedJob t in jobs)
      ListTile(
        title: Text(display(t.job.title, settings)),
        subtitle: Text(
          <String>[
            if (t.job.employer.isNotEmpty) display(t.job.employer, settings),
            if (t.stageDates[stage] case final DateTime date) formatDate(date),
            if (t.notes.isNotEmpty) t.notes.split('\n').first,
          ].join(' · '),
        ),
        onTap: () => context.push(jobRoute(t.job.id)),
      ),
  ];
}

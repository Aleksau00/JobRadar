/// One job: summary, why it matched, sources and actions (FR-25), plus its pipeline stage and
/// notes once it is tracked (FR-26).
library;

import 'dart:async';
import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../config.dart';
import '../data/store.dart';
import '../domain/job.dart';
import '../domain/settings.dart';
import '../domain/tracking.dart';
import '../providers.dart';
import '../services/platform.dart';
import 'format.dart';
import 'widgets.dart';

/// A pre-filled GitHub issue about a wrong match. Nothing is sent until the user submits it.
String reportUrl(Job job) => Uri.parse('$repositoryUrl/issues/new')
    .replace(
      queryParameters: <String, String>{
        'title': 'Not relevant: ${job.title}',
        'body': <String>[
          'Job ID: ${job.id}',
          'Tier: ${job.tier.wire}',
          'Match reasons: ${job.matchReasons.join(', ')}',
          '',
          'What is wrong: ',
        ].join('\n'),
      },
    )
    .toString();

class DetailScreen extends ConsumerStatefulWidget {
  const DetailScreen({super.key, required this.jobId});

  final String jobId;

  @override
  ConsumerState<DetailScreen> createState() => _DetailScreenState();
}

class _DetailScreenState extends ConsumerState<DetailScreen> {
  @override
  void initState() {
    super.initState();
    // Opened jobs are not news any more.
    unawaited(
      ref
          .read(storeProvider)
          .markShown(widget.jobId, 'seen', ref.read(clockProvider)()),
    );
  }

  @override
  Widget build(BuildContext context) {
    final Feed? feed = ref.watch(feedProvider).value;
    final TrackedJob? tracked =
        (ref.watch(trackedProvider).value ?? <TrackedJob>[])
            .where((TrackedJob t) => t.job.id == widget.jobId)
            .firstOrNull;
    // A tapped push can be ahead of the feed: the message itself carried the job (§10.4).
    final String? pushed = ref
        .watch(storedValueProvider(Keys.pushedJob(widget.jobId)))
        .value;
    final Job? job =
        feed?.byId(widget.jobId) ??
        tracked?.job ??
        (pushed == null ? null : Job.tryParse(jsonDecode(pushed)));
    if (job == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Job')),
        body: Column(
          children: <Widget>[
            const EmptyMessage('This job is not in the saved feed.'),
            FilledButton(
              onPressed: () => ref.read(refreshProvider.notifier).refresh(),
              child: const Text('Refresh'),
            ),
          ],
        ),
      );
    }
    final DateTime now = ref.watch(clockProvider)();
    final AppSettings settings = ref.watch(currentSettingsProvider);
    final String? deadline = deadlineText(job, now);
    final bool gone = feed != null && feed.byId(job.id) == null;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Job'),
        actions: <Widget>[
          IconButton(
            tooltip: 'Share',
            icon: const Icon(Icons.share),
            onPressed: () => ref
                .read(platformProvider)
                .share(
                  '${job.title} – ${job.employer}\n'
                  '${job.sources.firstOrNull?.url ?? ''}',
                ),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.only(bottom: 32),
        children: <Widget>[
          if (gone)
            const NoticeCard(
              icon: Icons.history,
              text: 'This ad has left the feed. Saved details are shown.',
            )
          else if (!job.isOpen || job.isExpired(now))
            const NoticeCard(
              icon: Icons.event_busy,
              text: 'This ad is closed.',
            ),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  display(job.title, settings),
                  style: Theme.of(context).textTheme.headlineSmall,
                ),
                if (job.employer.isNotEmpty)
                  Text(
                    display(job.employer, settings),
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                const SizedBox(height: 12),
                _fact('Place', placesText(job.places)),
                _fact('Level', job.level.label),
                _fact('Tier', job.tier.label),
                _fact('Type', job.opportunityType.label),
                if (employmentLabels[job.employmentType]
                    case final String label)
                  _fact('Employment', label),
                if (job.salary case final Salary salary)
                  _fact('Salary', salaryText(salary)),
                if (job.deadline case final DateTime date)
                  _fact('Deadline', '${formatDate(date)} · $deadline'),
                _fact('First seen', formatDateTime(job.firstSeenAt)),
                if (job.snippet.isNotEmpty) ...<Widget>[
                  const SizedBox(height: 12),
                  Text(display(job.snippet, settings)),
                ],
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Wrap(
              spacing: 8,
              runSpacing: 8,
              children: <Widget>[
                if (job.sources.isNotEmpty)
                  FilledButton.icon(
                    icon: const Icon(Icons.open_in_browser),
                    label: const Text('Open ad'),
                    onPressed: () => _open(job.sources.first.url),
                  ),
                OutlinedButton.icon(
                  icon: const Icon(Icons.bookmark_add_outlined),
                  label: Text(tracked == null ? 'Save' : 'Saved'),
                  onPressed: tracked == null
                      ? () => _setStage(job, Stage.saved)
                      : null,
                ),
                OutlinedButton.icon(
                  icon: const Icon(Icons.send_outlined),
                  label: const Text('Applied'),
                  onPressed: tracked?.hasApplied ?? false
                      ? null
                      : () => _setStage(job, Stage.applied),
                ),
                OutlinedButton.icon(
                  icon: const Icon(Icons.visibility_off_outlined),
                  label: const Text('Hide'),
                  onPressed: () => _hide(job),
                ),
              ],
            ),
          ),
          if (tracked != null)
            _Tracking(key: ValueKey<String>(job.id), tracked: tracked),
          if (job.matchReasons.isNotEmpty) ...<Widget>[
            const SectionHeader('Why it matched'),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Wrap(
                spacing: 6,
                runSpacing: 6,
                children: <Widget>[
                  for (final String reason in job.matchReasons)
                    JobBadge(display(reason, settings)),
                ],
              ),
            ),
          ],
          const SectionHeader('Sources'),
          for (final SourceRef source in job.sources)
            ListTile(
              leading: const Icon(Icons.link),
              title: Text(source.source),
              subtitle: Text(
                source.url,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              onTap: () => _open(source.url),
            ),
        ],
      ),
    );
  }

  Widget _fact(String label, String value) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 2),
    child: Text('$label: $value'),
  );

  Future<void> _open(String url) async {
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    if (!await ref.read(platformProvider).openInApp(url)) {
      messenger.showSnackBar(
        const SnackBar(content: Text('Could not open the link.')),
      );
    }
  }

  Future<void> _setStage(Job job, Stage stage) =>
      ref.read(storeProvider).setStage(job, stage, ref.read(clockProvider)());

  Future<void> _hide(Job job) async {
    final HideReason? reason = await showModalBottomSheet<HideReason>(
      context: context,
      showDragHandle: true,
      builder: (BuildContext context) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            for (final HideReason reason in HideReason.values)
              ListTile(
                title: Text(reason.label),
                onTap: () => Navigator.pop(context, reason),
              ),
          ],
        ),
      ),
    );
    if (reason == null || !mounted) {
      return;
    }
    final Store store = ref.read(storeProvider);
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    final PlatformActions platform = ref.read(platformProvider);
    await store.hide(job, reason, ref.read(clockProvider)());
    messenger.showSnackBar(
      SnackBar(
        content: const Text('Job hidden.'),
        persist: false,
        action: SnackBarAction(
          label: 'Undo',
          onPressed: () => unawaited(store.unhide(job.id)),
        ),
      ),
    );
    if (reason == HideReason.notRelevant && mounted) {
      final bool? wanted = await showDialog<bool>(
        context: context,
        builder: (BuildContext context) => AlertDialog(
          title: const Text('Report this match?'),
          content: const Text(
            'Opens a pre-filled GitHub issue with the job ID and match reasons, '
            'so the rules can be tuned. Nothing is sent until you submit it.',
          ),
          actions: <Widget>[
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('No'),
            ),
            TextButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Report'),
            ),
          ],
        ),
      );
      if (wanted ?? false) {
        unawaited(platform.openExternal(reportUrl(job)));
      }
    }
    if (mounted && context.canPop()) {
      context.pop();
    }
  }
}

/// Stage, stage dates and notes of a tracked job.
class _Tracking extends ConsumerStatefulWidget {
  const _Tracking({super.key, required this.tracked});

  final TrackedJob tracked;

  @override
  ConsumerState<_Tracking> createState() => _TrackingState();
}

class _TrackingState extends ConsumerState<_Tracking> {
  late final TextEditingController _notes = TextEditingController(
    text: widget.tracked.notes,
  );

  @override
  void dispose() {
    _notes.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final TrackedJob tracked = widget.tracked;
    final Store store = ref.read(storeProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        const SectionHeader('Your application'),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Wrap(
                spacing: 6,
                children: <Widget>[
                  for (final Stage stage in Stage.values)
                    ChoiceChip(
                      label: Text(stage.label),
                      selected: tracked.stage == stage,
                      onSelected: (_) => store.setStage(
                        tracked.job,
                        stage,
                        ref.read(clockProvider)(),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 8),
              for (final Stage stage in Stage.values)
                if (tracked.stageDates[stage] case final DateTime date)
                  Text('${stage.label}: ${formatDate(date)}'),
              const SizedBox(height: 8),
              TextField(
                controller: _notes,
                minLines: 2,
                maxLines: 6,
                decoration: const InputDecoration(
                  labelText: 'Notes',
                  border: OutlineInputBorder(),
                ),
                onChanged: (String text) =>
                    store.setNotes(tracked.job.id, text),
              ),
              TextButton(
                onPressed: () => store.untrack(tracked.job.id),
                child: const Text('Remove from pipeline'),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

/// The application pipeline (FR-26) and hidden jobs.
library;

import 'job.dart';

enum Stage {
  saved('Saved'),
  applied('Applied'),
  interview('Interview'),
  offer('Offer'),
  rejected('Rejected');

  const Stage(this.label);
  final String label;
}

class TrackedJob {
  const TrackedJob({
    required this.job,
    required this.stage,
    required this.stageDates,
    required this.notes,
  });

  /// The snapshot taken from the feed; it stays after the ad is gone.
  final Job job;
  final Stage stage;
  final Map<Stage, DateTime> stageDates;
  final String notes;

  /// Applied or further: no more deadline reminders or "closing soon".
  bool get hasApplied => stage != Stage.saved;
}

enum HideReason {
  notRelevant('not_relevant', 'Not relevant'),
  notInterested('not_interested', 'Not interested');

  const HideReason(this.wire, this.label);
  final String wire;
  final String label;
}

/// What is hidden, matched by job id or by any of its source listings.
class HiddenJobs {
  const HiddenJobs({
    this.ids = const <String>{},
    this.sourceKeys = const <String>{},
  });

  final Set<String> ids;
  final Set<String> sourceKeys;

  bool contains(Job job) =>
      ids.contains(job.id) ||
      job.sources.any((SourceRef s) => sourceKeys.contains(s.key));
}

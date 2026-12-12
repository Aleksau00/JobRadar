/// The public feed (prd.md §11), as published by `scraper/posaoradar/models.py`.
///
/// Parsing is lenient on purpose: an enum value the app does not know yet must never make a job
/// disappear (recall first).
library;

typedef JsonMap = Map<String, Object?>;

/// Feed format the app understands.
const int supportedSchemaVersion = 1;

enum Tier {
  core('core', 'Core'),
  adjacent('adjacent', 'Adjacent'),
  stretch('stretch', 'Stretch'),
  possible('possible', 'Possible match'),
  listOnly('list_only', 'List only');

  const Tier(this.wire, this.label);
  final String wire;
  final String label;
}

enum JobCategory {
  dev('dev', 'Development'),
  qa('qa', 'QA'),
  ops('ops', 'IT ops & support'),
  teaching('teaching', 'Teaching'),
  adjacent('adjacent', 'IT-adjacent');

  const JobCategory(this.wire, this.label);
  final String wire;
  final String label;
}

enum Level {
  intern('intern', 'Intern'),
  junior('junior', 'Junior'),
  medior('medior', 'Mid-level'),
  senior('senior', 'Senior'),
  unknown('unknown', 'Level not stated');

  const Level(this.wire, this.label);
  final String wire;
  final String label;
}

enum OpportunityType {
  job('job', 'Job'),
  internship('internship', 'Internship'),
  programme('programme', 'Programme');

  const OpportunityType(this.wire, this.label);
  final String wire;
  final String label;
}

enum Sector {
  private('private', 'Private'),
  public('public', 'Public');

  const Sector(this.wire, this.label);
  final String wire;
  final String label;
}

const String unknownPlace = 'unknown';

/// Place ids of `config/filters.yaml`, in the order they are shown.
const Map<String, String> placeLabels = <String, String>{
  'beograd': 'Belgrade',
  'novi-sad': 'Novi Sad',
  'sabac': 'Šabac',
  'loznica': 'Loznica',
  'mali-zvornik': 'Mali Zvornik',
  'bogatic': 'Bogatić',
  'vladimirci': 'Vladimirci',
  'koceljeva': 'Koceljeva',
  'krupanj': 'Krupanj',
  'ljubovija': 'Ljubovija',
};

const Map<String, String> employmentLabels = <String, String>{
  'full_time': 'Full time',
  'part_time': 'Part time',
  'fixed_term': 'Fixed term',
  'substitute': 'Substitute',
  'freelance': 'Freelance',
};

T? _byWire<T extends Enum>(
  List<T> values,
  String Function(T) wire,
  Object? raw,
) {
  for (final T value in values) {
    if (wire(value) == raw) {
      return value;
    }
  }
  return null;
}

String _text(Object? raw) => raw is String ? raw : '';

String? _optionalText(Object? raw) => raw is String ? raw : null;

double? _number(Object? raw) => raw is num ? raw.toDouble() : null;

List<String> _strings(Object? raw) =>
    raw is List<Object?> ? raw.whereType<String>().toList() : <String>[];

DateTime? _time(Object? raw) =>
    raw is String ? DateTime.tryParse(raw)?.toLocal() : null;

/// A plain calendar date (`2026-12-26`), kept at midnight local time.
DateTime? _date(Object? raw) {
  final DateTime? parsed = raw is String ? DateTime.tryParse(raw) : null;
  return parsed == null
      ? null
      : DateTime(parsed.year, parsed.month, parsed.day);
}

class Salary {
  const Salary({this.min, this.max, this.currency, this.net, this.period});

  factory Salary.fromJson(JsonMap json) => Salary(
    min: _number(json['min']),
    max: _number(json['max']),
    currency: _optionalText(json['currency']),
    net: json['net'] is bool ? json['net']! as bool : null,
    period: _optionalText(json['period']),
  );

  final double? min;
  final double? max;
  final String? currency;
  final bool? net;
  final String? period;
}

class SourceRef {
  const SourceRef({
    required this.source,
    required this.url,
    required this.sourceId,
  });

  factory SourceRef.fromJson(JsonMap json) => SourceRef(
    source: _text(json['source']),
    url: _text(json['url']),
    sourceId: _text(json['source_id']),
  );

  final String source;
  final String url;
  final String sourceId;

  String get key => '$source:$sourceId';
}

class Job {
  Job._(this.raw);

  /// Returns null when the entry has no id or title, so one bad row never breaks the feed.
  static Job? tryParse(Object? json) {
    if (json is! Map<String, Object?>) {
      return null;
    }
    final Job job = Job._(json);
    return job.id.isEmpty || job.title.isEmpty ? null : job;
  }

  /// The original JSON, stored as the snapshot of a tracked job.
  final JsonMap raw;

  late final String id = _text(raw['id']);
  late final String title = _text(raw['title']);
  late final String employer = _text(raw['employer']);
  late final Sector sector =
      _byWire(Sector.values, (Sector s) => s.wire, raw['sector']) ??
      Sector.private;
  late final List<String> places = _strings(raw['places']);
  late final JobCategory? category = _byWire(
    JobCategory.values,
    (JobCategory c) => c.wire,
    raw['category'],
  );
  late final Level level =
      _byWire(Level.values, (Level l) => l.wire, raw['level']) ?? Level.unknown;
  late final double? requiredYears = _number(raw['required_years']);

  /// An unknown tier counts as *Possible*: it stays visible and alerts silently.
  late final Tier tier =
      _byWire(Tier.values, (Tier t) => t.wire, raw['tier']) ?? Tier.possible;
  late final OpportunityType opportunityType =
      _byWire(
        OpportunityType.values,
        (OpportunityType o) => o.wire,
        raw['opportunity_type'],
      ) ??
      OpportunityType.job;
  late final String? employmentType = _optionalText(raw['employment_type']);
  late final String workMode = _text(raw['work_mode']);
  late final Salary? salary = switch (raw['salary']) {
    final Map<String, Object?> json => Salary.fromJson(json),
    _ => null,
  };
  late final DateTime? deadline = _date(raw['deadline']);
  late final DateTime firstSeenAt =
      _time(raw['first_seen_at']) ?? DateTime.fromMillisecondsSinceEpoch(0);
  late final DateTime updatedAt = _time(raw['updated_at']) ?? firstSeenAt;
  late final bool isOpen = raw['status'] != 'closed';
  late final List<SourceRef> sources = switch (raw['sources']) {
    final List<Object?> list =>
      list.whereType<Map<String, Object?>>().map(SourceRef.fromJson).toList(),
    _ => <SourceRef>[],
  };
  late final String snippet = _text(raw['snippet']);
  late final List<String> tags = _strings(raw['tags']);
  late final List<String> matchReasons = _strings(raw['match_reasons']);

  /// The deadline has passed (the deadline day itself still counts as open).
  bool isExpired(DateTime now) {
    final DateTime? d = deadline;
    return d != null && daysBetween(now, d) < 0;
  }

  /// Days left until the deadline; 0 on the day itself.
  int? daysLeft(DateTime now) {
    final DateTime? d = deadline;
    return d == null ? null : daysBetween(now, d);
  }

  /// The source changed the ad after we first saw it, within the last week (FR-19).
  bool isRecentlyUpdated(DateTime now) =>
      updatedAt.difference(firstSeenAt) > const Duration(minutes: 1) &&
      now.difference(updatedAt) < const Duration(days: 7);
}

/// Calendar days from [from] to [to], unaffected by daylight-saving changes.
int daysBetween(DateTime from, DateTime to) => DateTime.utc(
  to.year,
  to.month,
  to.day,
).difference(DateTime.utc(from.year, from.month, from.day)).inDays;

class Feed {
  const Feed({required this.generatedAt, required this.jobs});

  /// Throws [FormatException] when the document is not a feed this app can read.
  factory Feed.fromJson(Object? json) {
    if (json is! Map<String, Object?> ||
        json['schema_version'] != supportedSchemaVersion) {
      throw const FormatException('Unsupported feed format');
    }
    final DateTime? generatedAt = _time(json['generated_at']);
    final Object? jobs = json['jobs'];
    if (generatedAt == null || jobs is! List<Object?>) {
      throw const FormatException('Feed is missing generated_at or jobs');
    }
    return Feed(
      generatedAt: generatedAt,
      jobs: jobs.map(Job.tryParse).whereType<Job>().toList(),
    );
  }

  final DateTime generatedAt;
  final List<Job> jobs;

  Job? byId(String id) {
    for (final Job job in jobs) {
      if (job.id == id) {
        return job;
      }
    }
    return null;
  }
}

class SourceHealth {
  const SourceHealth({
    required this.name,
    required this.lastSuccessAt,
    required this.lastError,
    required this.itemsFound,
    required this.consecutiveFailures,
  });

  final String name;
  final DateTime? lastSuccessAt;
  final String? lastError;
  final int itemsFound;
  final int consecutiveFailures;
}

class FeedMeta {
  const FeedMeta({
    required this.generatedAt,
    required this.runUrl,
    required this.sources,
  });

  factory FeedMeta.fromJson(Object? json) {
    if (json is! Map<String, Object?> ||
        json['schema_version'] != supportedSchemaVersion) {
      throw const FormatException('Unsupported meta format');
    }
    final DateTime? generatedAt = _time(json['generated_at']);
    final Object? sources = json['sources'];
    if (generatedAt == null || sources is! Map<String, Object?>) {
      throw const FormatException('Meta is missing generated_at or sources');
    }
    return FeedMeta(
      generatedAt: generatedAt,
      runUrl: _optionalText(json['run_url']),
      sources: <SourceHealth>[
        for (final MapEntry<String, Object?> entry in sources.entries)
          if (entry.value case final Map<String, Object?> value)
            SourceHealth(
              name: entry.key,
              lastSuccessAt: _time(value['last_success_at']),
              lastError: _optionalText(value['last_error']),
              itemsFound: _number(value['items_found'])?.toInt() ?? 0,
              consecutiveFailures:
                  _number(value['consecutive_failures'])?.toInt() ?? 0,
            ),
      ]..sort((SourceHealth a, SourceHealth b) => a.name.compareTo(b.name)),
    );
  }

  final DateTime generatedAt;
  final String? runUrl;
  final List<SourceHealth> sources;
}

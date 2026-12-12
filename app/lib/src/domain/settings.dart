/// Everything the user can change on the phone (FR-27, FR-39). Switches are stored as the set of
/// things turned *off*, so a new place or type starts switched on.
library;

import 'job.dart';

enum AlertMode {
  sound('Sound'),
  silent('Silent'),
  off('Off');

  const AlertMode(this.label);
  final String label;
}

enum AppThemeChoice {
  system('System'),
  light('Light'),
  dark('Dark');

  const AppThemeChoice(this.label);
  final String label;
}

/// Tiers that can alert; *List only* never does (prd.md §6.6).
const List<Tier> alertingTiers = <Tier>[
  Tier.core,
  Tier.adjacent,
  Tier.stretch,
  Tier.possible,
];

const Map<Tier, AlertMode> defaultTierModes = <Tier, AlertMode>{
  Tier.core: AlertMode.sound,
  Tier.adjacent: AlertMode.silent,
  Tier.stretch: AlertMode.silent,
  Tier.possible: AlertMode.silent,
};

/// Technology tags the scraper emits (`tech_tags` in `config/filters.yaml`).
const List<String> knownStackTags = <String>[
  'java',
  'kotlin',
  'c#',
  '.net',
  'javascript',
  'typescript',
  'node',
  'react',
  'angular',
  'vue',
  'python',
  'php',
  'c++',
  'sql',
  'android',
  'flutter',
  'linux',
  'docker',
  'kubernetes',
  'aws',
  'azure',
];

const Set<String> defaultStackTags = <String>{
  'java',
  'kotlin',
  'c#',
  '.net',
  'javascript',
  'typescript',
};

class AppSettings {
  const AppSettings({
    this.disabledPlaces = const <String>{},
    this.disabledCategories = const <JobCategory>{},
    this.disabledTypes = const <OpportunityType>{},
    this.tierModes = defaultTierModes,
    this.quietStart = 23 * 60,
    this.quietEnd = 7 * 60,
    this.digestTime = 7 * 60,
    this.reminderDays = 2,
    this.stackTags = defaultStackTags,
    this.transliterate = false,
    this.theme = AppThemeChoice.system,
  });

  /// Anything missing or unreadable falls back to the default.
  factory AppSettings.fromJson(Object? json) {
    if (json is! Map<String, Object?>) {
      return const AppSettings();
    }
    const AppSettings defaults = AppSettings();
    Set<String> strings(String key, Set<String> fallback) =>
        switch (json[key]) {
          final List<Object?> list => list.whereType<String>().toSet(),
          _ => fallback,
        };
    int number(String key, int fallback) => switch (json[key]) {
      final num value => value.toInt(),
      _ => fallback,
    };
    final Set<String> categories = strings('disabledCategories', <String>{});
    final Set<String> types = strings('disabledTypes', <String>{});
    final Object? modes = json['tierModes'];
    AlertMode mode(Tier tier) {
      final Object? name = modes is Map<String, Object?>
          ? modes[tier.wire]
          : null;
      return AlertMode.values.asNameMap()[name] ?? defaultTierModes[tier]!;
    }

    return AppSettings(
      disabledPlaces: strings('disabledPlaces', defaults.disabledPlaces),
      disabledCategories: <JobCategory>{
        for (final JobCategory c in JobCategory.values)
          if (categories.contains(c.wire)) c,
      },
      disabledTypes: <OpportunityType>{
        for (final OpportunityType o in OpportunityType.values)
          if (types.contains(o.wire)) o,
      },
      tierModes: <Tier, AlertMode>{
        for (final Tier tier in alertingTiers) tier: mode(tier),
      },
      quietStart: number('quietStart', defaults.quietStart),
      quietEnd: number('quietEnd', defaults.quietEnd),
      digestTime: number('digestTime', defaults.digestTime),
      reminderDays: number('reminderDays', defaults.reminderDays),
      stackTags: strings('stackTags', defaults.stackTags),
      transliterate: json['transliterate'] == true,
      theme:
          AppThemeChoice.values.asNameMap()[json['theme']] ??
          AppThemeChoice.system,
    );
  }

  final Set<String> disabledPlaces;
  final Set<JobCategory> disabledCategories;
  final Set<OpportunityType> disabledTypes;
  final Map<Tier, AlertMode> tierModes;

  /// Times of day in minutes after midnight.
  final int quietStart;
  final int quietEnd;
  final int digestTime;

  /// Days before a saved job's deadline at which the reminder appears.
  final int reminderDays;
  final Set<String> stackTags;
  final bool transliterate;
  final AppThemeChoice theme;

  AlertMode modeFor(Tier tier) => tier == Tier.listOnly
      ? AlertMode.off
      : tierModes[tier] ?? defaultTierModes[tier]!;

  JsonMap toJson() => <String, Object?>{
    'disabledPlaces': disabledPlaces.toList(),
    'disabledCategories': <String>[for (final c in disabledCategories) c.wire],
    'disabledTypes': <String>[for (final o in disabledTypes) o.wire],
    'tierModes': <String, String>{
      for (final MapEntry<Tier, AlertMode> e in tierModes.entries)
        e.key.wire: e.value.name,
    },
    'quietStart': quietStart,
    'quietEnd': quietEnd,
    'digestTime': digestTime,
    'reminderDays': reminderDays,
    'stackTags': stackTags.toList(),
    'transliterate': transliterate,
    'theme': theme.name,
  };

  AppSettings copyWith({
    Set<String>? disabledPlaces,
    Set<JobCategory>? disabledCategories,
    Set<OpportunityType>? disabledTypes,
    Map<Tier, AlertMode>? tierModes,
    int? quietStart,
    int? quietEnd,
    int? digestTime,
    int? reminderDays,
    Set<String>? stackTags,
    bool? transliterate,
    AppThemeChoice? theme,
  }) => AppSettings(
    disabledPlaces: disabledPlaces ?? this.disabledPlaces,
    disabledCategories: disabledCategories ?? this.disabledCategories,
    disabledTypes: disabledTypes ?? this.disabledTypes,
    tierModes: tierModes ?? this.tierModes,
    quietStart: quietStart ?? this.quietStart,
    quietEnd: quietEnd ?? this.quietEnd,
    digestTime: digestTime ?? this.digestTime,
    reminderDays: reminderDays ?? this.reminderDays,
    stackTags: stackTags ?? this.stackTags,
    transliterate: transliterate ?? this.transliterate,
    theme: theme ?? this.theme,
  );
}

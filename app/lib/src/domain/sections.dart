/// Home sections, filters, search and ranking (FR-24, prd.md §6.7).
library;

import 'job.dart';
import 'text.dart';

const int closingSoonDays = 3;

class JobFilter {
  const JobFilter({
    this.places = const <String>{},
    this.categories = const <JobCategory>{},
    this.tiers = const <Tier>{},
    this.sectors = const <Sector>{},
    this.types = const <OpportunityType>{},
    this.query = '',
    this.showAll = false,
  });

  /// An empty set means "any".
  final Set<String> places;
  final Set<JobCategory> categories;
  final Set<Tier> tiers;
  final Set<Sector> sectors;
  final Set<OpportunityType> types;
  final String query;

  /// Also show *List only* jobs.
  final bool showAll;

  JobFilter copyWith({
    Set<String>? places,
    Set<JobCategory>? categories,
    Set<Tier>? tiers,
    Set<Sector>? sectors,
    Set<OpportunityType>? types,
    String? query,
    bool? showAll,
  }) => JobFilter(
    places: places ?? this.places,
    categories: categories ?? this.categories,
    tiers: tiers ?? this.tiers,
    sectors: sectors ?? this.sectors,
    types: types ?? this.types,
    query: query ?? this.query,
    showAll: showAll ?? this.showAll,
  );

  bool matches(Job job) {
    if (job.tier == Tier.listOnly &&
        !showAll &&
        !tiers.contains(Tier.listOnly)) {
      return false;
    }
    if (places.isNotEmpty && !job.places.any(places.contains)) {
      return false;
    }
    if (categories.isNotEmpty && !categories.contains(job.category)) {
      return false;
    }
    if (tiers.isNotEmpty && !tiers.contains(job.tier)) {
      return false;
    }
    if (sectors.isNotEmpty && !sectors.contains(job.sector)) {
      return false;
    }
    if (types.isNotEmpty && !types.contains(job.opportunityType)) {
      return false;
    }
    final String needle = normalise(query);
    if (needle.isEmpty) {
      return true;
    }
    final String haystack = normalise(
      <String>[job.title, job.employer, job.snippet, ...job.tags].join(' '),
    );
    return needle.split(' ').every(haystack.contains);
  }
}

class HomeSections {
  const HomeSections({
    required this.newSinceLastVisit,
    required this.closingSoon,
    required this.allOpen,
  });

  final List<Job> newSinceLastVisit;
  final List<Job> closingSoon;
  final List<Job> allOpen;

  bool get isEmpty => allOpen.isEmpty;
}

/// Core first, then jobs that use your stack, then newest (prd.md §6.7).
int Function(Job, Job) byRank(Set<String> stack) => (Job a, Job b) {
  final int tier = a.tier.index.compareTo(b.tier.index);
  if (tier != 0) {
    return tier;
  }
  int usesStack(Job job) => job.tags.any(stack.contains) ? 0 : 1;
  final int mine = usesStack(a).compareTo(usesStack(b));
  return mine != 0 ? mine : b.firstSeenAt.compareTo(a.firstSeenAt);
};

HomeSections buildSections({
  required Iterable<Job> jobs,
  required JobFilter filter,
  required Set<String> stack,
  required DateTime now,
  required DateTime lastVisit,
  required bool Function(Job) isHidden,
  required bool Function(Job) isApplied,
}) {
  final List<Job> open = <Job>[
    for (final Job job in jobs)
      if (job.isOpen &&
          !job.isExpired(now) &&
          !isHidden(job) &&
          filter.matches(job))
        job,
  ];
  final List<Job> fresh = <Job>[
    for (final Job job in open)
      if (job.firstSeenAt.isAfter(lastVisit)) job,
  ]..sort(byRank(stack));
  final List<Job> closing = <Job>[
    for (final Job job in open)
      if (job.daysLeft(now) case final int days
          when days <= closingSoonDays && !isApplied(job))
        job,
  ]..sort(byRank(stack));
  final List<Job> all = List<Job>.of(open)
    ..sort((Job a, Job b) => b.firstSeenAt.compareTo(a.firstSeenAt));
  return HomeSections(
    newSinceLastVisit: fresh,
    closingSoon: closing,
    allOpen: all,
  );
}

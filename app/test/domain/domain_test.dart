import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:jobradar/src/domain/sections.dart';
import 'package:jobradar/src/domain/text.dart';
import 'package:jobradar/src/domain/version.dart';
import 'package:jobradar/src/services/platform.dart';

import '../support/fixtures.dart';

void main() {
  group('feed parsing', () {
    test('reads the fields of prd.md §11', () {
      final Feed feed = Feed.fromJson(
        jsonDecode(
          feedJson(<JsonMap>[
            jobJson(
              deadline: '2026-12-26',
              salary: <String, Object?>{
                'min': 100000,
                'max': 140000,
                'currency': 'RSD',
                'net': true,
                'period': 'month',
              },
            ),
          ]),
        ),
      );
      final Job job = feed.jobs.single;
      expect(job.tier, Tier.core);
      expect(job.category, JobCategory.dev);
      expect(job.places, <String>['novi-sad']);
      expect(job.deadline, DateTime(2026, 12, 26));
      expect(job.daysLeft(noon), 14);
      expect(job.salary?.max, 140000);
      expect(job.sources.single.key, 'helloworld:helloworld-1');
    });

    test('one broken entry does not break the feed', () {
      final Feed feed = Feed.fromJson(<String, Object?>{
        'schema_version': 1,
        'generated_at': iso(noon),
        'jobs': <Object?>[
          42,
          <String, Object?>{'title': 'no id'},
          jobJson(),
        ],
      });
      expect(feed.jobs, hasLength(1));
    });

    test('wrong types in optional fields are tolerated', () {
      final Job job = Job.tryParse(<String, Object?>{
        ...jobJson(),
        'required_years': 'three',
        'salary': <String, Object?>{'min': 'a lot'},
        'places': 'novi-sad',
      })!;
      expect(job.requiredYears, isNull);
      expect(job.salary?.min, isNull);
      expect(job.places, isEmpty);
    });

    test('another schema version is refused', () {
      expect(
        () => Feed.fromJson(<String, Object?>{'schema_version': 2}),
        throwsFormatException,
      );
    });

    test('meta lists the sources by name', () {
      final FeedMeta meta = FeedMeta.fromJson(jsonDecode(metaJson()));
      expect(meta.sources.map((s) => s.name), <String>[
        'helloworld',
        'infostud',
      ]);
      expect(meta.sources.last.consecutiveFailures, 3);
    });
  });

  group('text', () {
    test('Cyrillic becomes Latin and keeps its case', () {
      expect(toLatin('Програмер у Шапцу'), 'Programer u Šapcu');
      expect(toLatin('Љубав ЉУБАВ џеп'), 'Ljubav LJUBAV džep');
    });

    test('search text ignores script and diacritics (NFR-12)', () {
      expect(normalise('  Шабац   Đorđe '), 'sabac djordje');
    });
  });

  group('sections', () {
    final List<Job> jobs = <Job>[
      makeJob(id: 'silent-new', tier: 'stretch', tags: <String>[]),
      makeJob(id: 'core-php', tags: <String>['php']),
      makeJob(
        id: 'core-java',
        firstSeen: noon.subtract(const Duration(days: 3)),
      ),
      makeJob(
        id: 'closing',
        deadline: '2026-12-14',
        firstSeen: noon.subtract(const Duration(days: 5)),
      ),
      makeJob(id: 'list', tier: 'list_only'),
      makeJob(id: 'closed', status: 'closed'),
      makeJob(id: 'expired', deadline: '2026-12-01'),
    ];

    HomeSections build({
      JobFilter filter = const JobFilter(),
      bool Function(Job)? hidden,
      bool Function(Job)? applied,
    }) => buildSections(
      jobs: jobs,
      filter: filter,
      stack: <String>{'java'},
      now: noon,
      lastVisit: noon.subtract(const Duration(hours: 24)),
      isHidden: hidden ?? (_) => false,
      isApplied: applied ?? (_) => false,
    );

    List<String> ids(List<Job> list) => <String>[for (final j in list) j.id];

    test('new: tier first, then your stack, then newest', () {
      expect(ids(build().newSinceLastVisit), <String>[
        'core-php',
        'silent-new',
      ]);
    });

    test('your stack ranks above other stacks in the same tier', () {
      final HomeSections sections = build(
        filter: const JobFilter(tiers: <Tier>{Tier.core}),
      );
      final List<Job> ranked = List<Job>.of(sections.allOpen)
        ..sort(byRank(<String>{'java'}));
      expect(ids(ranked).last, 'core-php');
    });

    test('all open is newest first, without closed, expired or list-only', () {
      expect(ids(build().allOpen), <String>[
        'silent-new',
        'core-php',
        'core-java',
        'closing',
      ]);
    });

    test('show all adds list-only jobs', () {
      expect(
        ids(build(filter: const JobFilter(showAll: true)).allOpen),
        contains('list'),
      );
    });

    test('closing soon is within 3 days and not yet applied', () {
      expect(ids(build().closingSoon), <String>['closing']);
      expect(build(applied: (j) => j.id == 'closing').closingSoon, isEmpty);
    });

    test('hidden jobs disappear everywhere', () {
      final HomeSections sections = build(hidden: (j) => j.id == 'closing');
      expect(ids(sections.allOpen), isNot(contains('closing')));
      expect(sections.closingSoon, isEmpty);
    });

    test('chips and search narrow the list', () {
      expect(
        build(filter: const JobFilter(places: <String>{'sabac'})).allOpen,
        isEmpty,
      );
      expect(ids(build(filter: const JobFilter(query: 'PHP acme')).allOpen), [
        'core-php',
      ]);
      // Typed in Cyrillic, found in the Latin title.
      expect(
        build(filter: const JobFilter(query: 'јунио ява')).allOpen,
        isEmpty,
      );
      expect(
        build(filter: const JobFilter(query: 'девелопер')).allOpen,
        isNotEmpty,
      );
    });
  });

  test('versions compare numerically', () {
    expect(isNewerVersion('v0.10.0', '0.9.9'), isTrue);
    expect(isNewerVersion('v1.0.0', '1.0.0'), isFalse);
    expect(isNewerVersion('nightly', '1.0.0'), isFalse);
  });

  test('only web links are opened', () {
    expect(webUri('https://example.com/a'), isNotNull);
    expect(webUri('javascript:alert(1)'), isNull);
    expect(webUri('file:///sdcard/x'), isNull);
    expect(webUri('intent://x#Intent;end'), isNull);
  });
}

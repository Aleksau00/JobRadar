import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/domain/alert.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:jobradar/src/domain/settings.dart';

import '../support/fixtures.dart';

AlertDecision decide(
  Job job, {
  AppSettings settings = const AppSettings(),
  bool alreadyShown = false,
  bool hidden = false,
  DateTime? now,
}) => decideAlert(
  job,
  settings,
  alreadyShown: alreadyShown,
  hidden: hidden,
  now: now ?? noon,
);

Matcher skips(SkipReason reason) =>
    isA<SkipAlert>().having((d) => d.reason, 'reason', reason);

Matcher shows(AlertMode mode) =>
    isA<ShowAlert>().having((d) => d.mode, 'mode', mode);

Matcher holds(AlertMode mode) =>
    isA<HoldAlert>().having((d) => d.mode, 'mode', mode);

void main() {
  group('default tier modes (prd.md §6.6)', () {
    test('Core alerts with sound', () {
      expect(decide(makeJob()), shows(AlertMode.sound));
    });

    for (final String tier in <String>['adjacent', 'stretch', 'possible']) {
      test('$tier is silent', () {
        expect(decide(makeJob(tier: tier)), shows(AlertMode.silent));
      });
    }

    test('List only never alerts', () {
      expect(decide(makeJob(tier: 'list_only')), skips(SkipReason.tierOff));
    });

    test('a tier the app does not know yet alerts silently', () {
      expect(decide(makeJob(tier: 'brand_new')), shows(AlertMode.silent));
    });
  });

  group('step 1: no notification', () {
    test('when already shown', () {
      expect(
        decide(makeJob(), alreadyShown: true),
        skips(SkipReason.alreadyShown),
      );
    });

    test('when hidden', () {
      expect(decide(makeJob(), hidden: true), skips(SkipReason.hidden));
    });

    test('when closed or past its deadline', () {
      expect(decide(makeJob(status: 'closed')), skips(SkipReason.closed));
      expect(decide(makeJob(deadline: '2026-12-11')), skips(SkipReason.closed));
    });

    test('but the deadline day itself still counts', () {
      expect(decide(makeJob(deadline: '2026-12-12')), shows(AlertMode.sound));
    });

    test('when its only place is switched off', () {
      const AppSettings settings = AppSettings(
        disabledPlaces: <String>{'novi-sad'},
      );
      expect(decide(makeJob(), settings: settings), skips(SkipReason.placeOff));
    });

    test('unless another of its places is still on', () {
      const AppSettings settings = AppSettings(
        disabledPlaces: <String>{'novi-sad'},
      );
      final Job job = makeJob(places: <String>['novi-sad', 'beograd']);
      expect(decide(job, settings: settings), shows(AlertMode.sound));
    });

    test('an unknown place is not switched off by the place switches', () {
      final AppSettings settings = AppSettings(
        disabledPlaces: placeLabels.keys.toSet(),
      );
      final Job job = makeJob(places: <String>['unknown']);
      expect(decide(job, settings: settings), shows(AlertMode.sound));
    });

    test('when the job type is switched off', () {
      const AppSettings settings = AppSettings(
        disabledCategories: <JobCategory>{JobCategory.dev},
      );
      expect(
        decide(makeJob(), settings: settings),
        skips(SkipReason.categoryOff),
      );
      expect(
        decide(makeJob(category: null), settings: settings),
        shows(AlertMode.sound),
      );
    });

    test('when the opportunity type is switched off', () {
      const AppSettings settings = AppSettings(
        disabledTypes: <OpportunityType>{OpportunityType.programme},
      );
      expect(
        decide(makeJob(opportunityType: 'programme'), settings: settings),
        skips(SkipReason.typeOff),
      );
    });

    test('when the tier is switched off', () {
      const AppSettings settings = AppSettings(
        tierModes: <Tier, AlertMode>{Tier.core: AlertMode.off},
      );
      expect(decide(makeJob(), settings: settings), skips(SkipReason.tierOff));
    });
  });

  group('step 3: quiet hours', () {
    DateTime at(int hour, [int minute = 0]) =>
        DateTime(2026, 12, 12, hour, minute);

    test('default 23:00 to 07:00 holds for the digest', () {
      expect(decide(makeJob(), now: at(22, 59)), shows(AlertMode.sound));
      expect(decide(makeJob(), now: at(23)), holds(AlertMode.sound));
      expect(decide(makeJob(), now: at(3)), holds(AlertMode.sound));
      expect(decide(makeJob(), now: at(6, 59)), holds(AlertMode.sound));
      expect(decide(makeJob(), now: at(7)), shows(AlertMode.sound));
    });

    test('a window inside one day works too', () {
      const AppSettings settings = AppSettings(
        quietStart: 13 * 60,
        quietEnd: 14 * 60,
      );
      expect(isQuiet(at(13, 30), settings), isTrue);
      expect(isQuiet(at(14), settings), isFalse);
      expect(isQuiet(at(3), settings), isFalse);
    });

    test('equal times switch quiet hours off', () {
      const AppSettings settings = AppSettings(quietStart: 0, quietEnd: 0);
      expect(isQuiet(at(0), settings), isFalse);
    });

    test('the digest is due at the next digest time after the hold', () {
      const AppSettings settings = AppSettings();
      final DateTime lateEvening = DateTime(2026, 12, 12, 23, 30);
      expect(nextDigestAfter(lateEvening, settings), DateTime(2026, 12, 13, 7));
      expect(nextDigestAfter(at(3), settings), at(7));
      expect(digestDue(at(3), at(6, 59), settings), isFalse);
      expect(digestDue(at(3), at(7), settings), isTrue);
      expect(digestDue(at(3), at(12), settings), isTrue);
    });
  });

  test('settings survive a round trip through JSON', () {
    const AppSettings settings = AppSettings(
      disabledPlaces: <String>{'sabac'},
      disabledCategories: <JobCategory>{JobCategory.qa},
      disabledTypes: <OpportunityType>{OpportunityType.internship},
      tierModes: <Tier, AlertMode>{
        Tier.core: AlertMode.silent,
        Tier.adjacent: AlertMode.off,
        Tier.stretch: AlertMode.sound,
        Tier.possible: AlertMode.silent,
      },
      quietStart: 60,
      quietEnd: 120,
      digestTime: 130,
      reminderDays: 5,
      stackTags: <String>{'java'},
      transliterate: true,
      theme: AppThemeChoice.dark,
    );
    final AppSettings copy = AppSettings.fromJson(settings.toJson());
    expect(copy.toJson(), settings.toJson());
  });

  test('unreadable settings fall back to the defaults', () {
    expect(
      AppSettings.fromJson('nonsense').toJson(),
      const AppSettings().toJson(),
    );
    expect(
      AppSettings.fromJson(<String, Object?>{'reminderDays': 'x'}).reminderDays,
      2,
    );
  });
}

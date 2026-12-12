/// Widget tests for Pipeline, Status and Settings.
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:jobradar/src/domain/settings.dart';
import 'package:jobradar/src/domain/tracking.dart';
import 'package:material_ui/material_ui.dart';

import '../support/app.dart';
import '../support/fixtures.dart';

void main() {
  group('pipeline screen', () {
    testWidgets('is empty at first', (WidgetTester tester) async {
      await TestApp().start(tester, location: '/pipeline');
      expect(find.textContaining('Nothing tracked yet'), findsOneWidget);
    });

    testWidgets('groups jobs by stage and opens them', (
      WidgetTester tester,
    ) async {
      final TestApp app = TestApp();
      await app.store.setStage(makeJob(id: 'a'), Stage.saved, noon);
      await app.store.setStage(
        makeJob(id: 'b', title: 'QA intern'),
        Stage.applied,
        noon,
      );
      await app.start(tester, location: '/pipeline');
      expect(find.text('Saved (1)'), findsOneWidget);
      expect(find.text('Applied (1)'), findsOneWidget);
      await tester.tap(find.text('QA intern'));
      await tester.pumpAndSettle();
      expect(find.text('Your application'), findsOneWidget);
    });
  });

  testWidgets('status screen shows the feed, sources and this month', (
    WidgetTester tester,
  ) async {
    final TestApp app = TestApp();
    await app.store.markShown('a', 'sound', noon);
    await app.start(tester, location: '/status');
    expect(find.text('Last scraper run'), findsOneWidget);
    expect(find.text('helloworld'), findsOneWidget);
    expect(find.textContaining('3 failures: HTTP 503'), findsOneWidget);
    expect(find.text('Version 0.3.0'), findsOneWidget);
    expect(
      find.descendant(
        of: find.widgetWithText(ListTile, 'Sound alerts'),
        matching: find.text('1'),
      ),
      findsOneWidget,
    );
  });

  group('settings screen', () {
    testWidgets('switches are saved at once', (WidgetTester tester) async {
      final TestApp app = TestApp();
      await app.start(tester, location: '/settings');

      await tester.tap(find.widgetWithText(SwitchListTile, 'Šabac'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(SwitchListTile, 'Teaching'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(SwitchListTile, 'Programme'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilterChip, 'python'));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey<String>('mode-core')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Off').last);
      await tester.pumpAndSettle();

      final AppSettings saved = await app.store.settings();
      expect(saved.disabledPlaces, <String>{'sabac'});
      expect(saved.disabledCategories, <JobCategory>{JobCategory.teaching});
      expect(saved.disabledTypes, <OpportunityType>{OpportunityType.programme});
      expect(saved.stackTags, contains('python'));
      expect(saved.modeFor(Tier.core), AlertMode.off);
    });

    testWidgets('hidden jobs can be restored', (WidgetTester tester) async {
      final TestApp app = TestApp();
      await app.store.hide(makeJob(), HideReason.notInterested, noon);
      await app.start(tester, location: '/settings');
      expect(find.text('1 hidden'), findsOneWidget);
      await tester.tap(find.text('Restore all'));
      await tester.pumpAndSettle();
      expect(find.text('0 hidden'), findsOneWidget);
    });
  });
}

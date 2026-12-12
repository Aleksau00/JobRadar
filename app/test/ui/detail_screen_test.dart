import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/data/store.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:jobradar/src/domain/tracking.dart';
import 'package:material_ui/material_ui.dart';

import '../support/app.dart';
import '../support/fixtures.dart';

TestApp makeApp() => TestApp(
  server: FakeServer(
    jobs: <JsonMap>[
      jobJson(
        deadline: '2026-12-20',
        salary: <String, Object?>{
          'min': 100000,
          'max': 140000,
          'currency': 'RSD',
          'net': true,
          'period': 'month',
        },
      ),
    ],
  ),
);

Future<TestApp> open(WidgetTester tester) async {
  final TestApp app = makeApp();
  await app.start(tester, location: '/job/helloworld-1');
  return app;
}

void main() {
  testWidgets('shows the summary, reasons and sources', (
    WidgetTester tester,
  ) async {
    await open(tester);
    expect(find.text('Junior Java Developer'), findsOneWidget);
    expect(find.text('Salary: 100,000–140,000 RSD net per month'), findsOne);
    expect(find.text('Deadline: 20 Dec 2026 · Closes in 8 days'), findsOne);
    expect(find.text('title:junior'), findsOneWidget);
    expect(find.text('https://example.com/helloworld-1'), findsOneWidget);
  });

  testWidgets('Open ad uses the in-app browser, Share shares the link', (
    WidgetTester tester,
  ) async {
    final TestApp app = await open(tester);
    await tester.tap(find.text('Open ad'));
    await tester.tap(find.byTooltip('Share'));
    expect(app.platform.openedInApp, <String>[
      'https://example.com/helloworld-1',
    ]);
    expect(app.platform.shared.single, contains('Acme'));
  });

  testWidgets('Save, move to a stage and keep notes', (
    WidgetTester tester,
  ) async {
    final TestApp app = await open(tester);
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(find.text('Your application'), findsOneWidget);
    await tester.tap(find.widgetWithText(ChoiceChip, 'Interview'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'Tuesday at 10');
    await tester.pumpAndSettle();
    final TrackedJob tracked = (await app.store.tracked()).single;
    expect(tracked.stage, Stage.interview);
    expect(tracked.notes, 'Tuesday at 10');
  });

  testWidgets('a tracked job stays after the ad leaves the feed', (
    WidgetTester tester,
  ) async {
    final TestApp app = makeApp();
    await app.store.setStage(makeJob(id: 'gone'), Stage.applied, noon);
    await app.start(tester, location: '/job/gone');
    expect(find.textContaining('has left the feed'), findsOneWidget);
    expect(find.text('Junior Java Developer'), findsOneWidget);
  });

  testWidgets('Hide as not relevant offers a report', (
    WidgetTester tester,
  ) async {
    final TestApp app = await open(tester);
    await tester.tap(find.text('Hide'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Not relevant'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(TextButton, 'Report'));
    await tester.pumpAndSettle();
    final Uri report = Uri.parse(app.platform.openedExternal.single);
    expect(report.path, '/Aleksau00/JobRadar/issues/new');
    expect(report.queryParameters['body'], contains('helloworld-1'));
    expect((await app.store.hidden()).ids, <String>{'helloworld-1'});
    // Back on Home, without the hidden job.
    expect(find.text('No open jobs match these filters.'), findsOneWidget);
  });

  testWidgets('an unknown id says so', (WidgetTester tester) async {
    await makeApp().start(tester, location: '/job/nothing');
    expect(find.text('This job is not in the saved feed.'), findsOneWidget);
  });

  testWidgets('a pushed job opens before the feed lists it', (tester) async {
    final TestApp app = TestApp(server: FakeServer(jobs: <JsonMap>[]));
    await app.store.write(
      Keys.pushedJob('helloworld-1'),
      jsonEncode(jobJson()),
    );
    await app.start(tester, location: '/job/helloworld-1');
    expect(find.text('Junior Java Developer'), findsOneWidget);
  });
}

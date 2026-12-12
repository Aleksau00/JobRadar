import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:material_ui/material_ui.dart';

import '../support/app.dart';
import '../support/fixtures.dart';

List<JsonMap> jobs() => <JsonMap>[
  jobJson(),
  jobJson(
    id: 'closing',
    title: 'Системски администратор',
    employer: 'Gradska uprava',
    sector: 'public',
    places: <String>['sabac'],
    category: 'ops',
    deadline: '2026-12-14',
    firstSeen: noon.subtract(const Duration(days: 3)),
  ),
  jobJson(id: 'list', title: 'Senior Architect', tier: 'list_only'),
];

void main() {
  testWidgets('shows the three sections', (WidgetTester tester) async {
    final TestApp app = TestApp(server: FakeServer(jobs: jobs()));
    await app.start(tester);
    expect(find.text('New since last visit (1)'), findsOneWidget);
    expect(find.text('Closing soon (1)'), findsOneWidget);
    expect(find.text('All open (2)'), findsOneWidget);
    expect(find.text('Closes in 2 days'), findsNWidgets(2));
    expect(find.text('Senior Architect'), findsNothing);
  });

  testWidgets('Show all, chips and search filter the list', (
    WidgetTester tester,
  ) async {
    final TestApp app = TestApp(server: FakeServer(jobs: jobs()));
    await app.start(tester);

    await tester.ensureVisible(find.widgetWithText(FilterChip, 'Show all'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilterChip, 'Show all'));
    await tester.pumpAndSettle();
    expect(find.text('All open (3)'), findsOneWidget);

    await tester.ensureVisible(find.widgetWithText(FilterChip, 'Sector'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilterChip, 'Sector'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(CheckboxListTile, 'Public'));
    await tester.pumpAndSettle();
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    expect(find.text('All open (1)'), findsOneWidget);
    expect(find.text('Sector (1)'), findsOneWidget);

    await tester.enterText(find.byType(TextField), 'developer');
    await tester.pumpAndSettle();
    expect(find.text('No open jobs match these filters.'), findsOneWidget);
    await tester.tap(find.byTooltip('Clear search'));
    await tester.pumpAndSettle();
    expect(find.text('All open (1)'), findsOneWidget);
  });

  testWidgets('offline with nothing saved', (WidgetTester tester) async {
    final TestApp app = TestApp(server: FakeServer()..offline = true);
    await app.start(tester);
    expect(find.textContaining('Could not reach the feed'), findsOneWidget);
    expect(find.textContaining('No jobs saved yet'), findsOneWidget);
  });

  testWidgets('stale banner and update prompt', (WidgetTester tester) async {
    final FakeServer server = FakeServer(jobs: jobs())
      ..generatedAt = noon.subtract(const Duration(hours: 5))
      ..releaseTag = 'v0.4.0';
    final TestApp app = TestApp(server: server);
    await app.start(tester);
    expect(find.textContaining('out of date'), findsOneWidget);
    expect(find.text('Version v0.4.0 is available.'), findsOneWidget);
    await tester.tap(find.widgetWithText(TextButton, 'Download'));
    expect(app.platform.openedExternal.single, endsWith('.apk'));
  });
}

/// The main flow on a headless engine: a job appears, is opened, saved, applied to, and survives
/// the ad leaving the feed. A run on a real device is still to be added (NFR-10).
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:material_ui/material_ui.dart';

import 'support/app.dart';
import 'support/fixtures.dart';

void main() {
  testWidgets('from a new job to the pipeline', (WidgetTester tester) async {
    final TestApp app = TestApp(server: FakeServer(jobs: <JsonMap>[jobJson()]));
    await app.start(tester);

    await tester.tap(find.text('Junior Java Developer').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Applied').first);
    await tester.pumpAndSettle();
    await tester.pageBack();
    await tester.pumpAndSettle();

    // The ad disappears; pull to refresh.
    app.server.jobs = <JsonMap>[];
    await tester.fling(find.byType(ListView), const Offset(0, 1500), 1000);
    await tester.pumpAndSettle();
    expect(find.text('No open jobs match these filters.'), findsOneWidget);

    await tester.tap(find.byTooltip('Pipeline'));
    await tester.pumpAndSettle();
    expect(find.text('Applied (1)'), findsOneWidget);
    expect(find.text('Junior Java Developer'), findsOneWidget);
  });
}

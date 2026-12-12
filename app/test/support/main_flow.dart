/// The main flow: a job appears, is opened, applied to, and survives the ad leaving the feed.
/// Run headless by `test/main_flow_test.dart` and on a device by `integration_test/`.
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'fixtures.dart';

Future<void> mainFlow(WidgetTester tester, {bool tallWindow = true}) async {
  final TestApp app = TestApp(server: FakeServer(jobs: <JsonMap>[jobJson()]));
  await app.start(tester, tallWindow: tallWindow);

  await tester.tap(find.text('Junior Java Developer').first);
  await tester.pumpAndSettle();
  await tester.ensureVisible(find.text('Applied').first);
  await tester.tap(find.text('Applied').first);
  await tester.pumpAndSettle();
  await tester.pageBack();
  await tester.pumpAndSettle();

  // The ad disappears; pull to refresh.
  app.server.jobs = <JsonMap>[];
  // The pull needed grows with the height of the list.
  final double pull = tester.getSize(find.byType(ListView)).height / 2;
  await tester.fling(find.byType(ListView), Offset(0, pull), 1000);
  await tester.pumpAndSettle();
  expect(find.text('No open jobs match these filters.'), findsOneWidget);

  await tester.tap(find.byTooltip('Pipeline'));
  await tester.pumpAndSettle();
  expect(find.text('Applied (1)'), findsOneWidget);
  expect(find.text('Junior Java Developer'), findsOneWidget);
}

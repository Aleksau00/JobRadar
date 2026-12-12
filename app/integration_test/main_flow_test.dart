/// The main flow on a real Android device or emulator (NFR-10), with the real SQLite library
/// and renderer; the server stays fake.
///
/// Warning: `flutter test integration_test` replaces the installed app with a debug build.
/// Use an emulator, not a phone that holds your pipeline.
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

import '../test/support/main_flow.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  testWidgets(
    'from a new job to the pipeline',
    (WidgetTester tester) => mainFlow(tester, tallWindow: false),
  );
}

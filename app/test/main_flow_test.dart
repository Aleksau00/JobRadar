/// The main flow on a headless engine; `integration_test/` runs the same on a device.
library;

import 'package:flutter_test/flutter_test.dart';

import 'support/main_flow.dart';

void main() {
  testWidgets('from a new job to the pipeline', mainFlow);
}

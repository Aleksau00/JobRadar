/// Comparing release tags such as `v1.2.3` (FR-33).
library;

List<int>? parseVersion(String text) {
  final RegExpMatch? match = RegExp(r'^v?(\d+)\.(\d+)\.(\d+)')
      .firstMatch(text.trim());
  if (match == null) {
    return null;
  }
  return <int>[for (int i = 1; i <= 3; i++) int.parse(match.group(i)!)];
}

bool isNewerVersion(String candidate, String current) {
  final List<int>? a = parseVersion(candidate);
  final List<int>? b = parseVersion(current);
  if (a == null || b == null) {
    return false;
  }
  for (int i = 0; i < 3; i++) {
    if (a[i] != b[i]) {
      return a[i] > b[i];
    }
  }
  return false;
}

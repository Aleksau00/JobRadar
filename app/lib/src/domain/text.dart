/// Serbian text helpers: Cyrillic to Latin (FR-37) and search normalisation (prd.md §6.1).
library;

const Map<String, String> _cyrillic = <String, String>{
  'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'ђ': 'đ', 'е': 'e',
  'ж': 'ž', 'з': 'z', 'и': 'i', 'ј': 'j', 'к': 'k', 'л': 'l', 'љ': 'lj',
  'м': 'm', 'н': 'n', 'њ': 'nj', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's',
  'т': 't', 'ћ': 'ć', 'у': 'u', 'ф': 'f', 'х': 'h', 'ц': 'c', 'ч': 'č',
  'џ': 'dž', 'ш': 'š', //
};

const Map<String, String> _diacritics = <String, String>{
  'č': 'c',
  'ć': 'c',
  'š': 's',
  'ž': 'z',
  'đ': 'dj',
};

/// Cyrillic letters become Latin ones; everything else is unchanged. Capital letters keep their
/// case, and a digraph follows the next letter (`Љубав` → `Ljubav`, `ЉУБАВ` → `LJUBAV`).
String toLatin(String input) {
  final List<String> chars = input.split('');
  final StringBuffer out = StringBuffer();
  for (int i = 0; i < chars.length; i++) {
    final String char = chars[i];
    final String lower = char.toLowerCase();
    final String? latin = _cyrillic[lower];
    if (latin == null) {
      out.write(char);
    } else if (char == lower) {
      out.write(latin);
    } else {
      final String next = i + 1 < chars.length ? chars[i + 1] : '';
      final bool allCaps = next.isNotEmpty && next != next.toLowerCase();
      out.write(
        allCaps
            ? latin.toUpperCase()
            : latin[0].toUpperCase() + latin.substring(1),
      );
    }
  }
  return out.toString();
}

/// Latin script, lower case, no diacritics, single spaces.
String normalise(String input) {
  String text = toLatin(input).toLowerCase();
  for (final MapEntry<String, String> entry in _diacritics.entries) {
    text = text.replaceAll(entry.key, entry.value);
  }
  return text.replaceAll(RegExp(r'\s+'), ' ').trim();
}

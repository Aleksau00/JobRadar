/// Display text for dates, deadlines, places and salaries.
library;

import '../domain/job.dart';
import '../domain/settings.dart';
import '../domain/text.dart';

const List<String> _months = <String>[
  'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', //
  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
];

String formatDate(DateTime date) =>
    '${date.day} ${_months[date.month - 1]} ${date.year}';

String formatClock(int minutes) {
  String two(int value) => value.toString().padLeft(2, '0');
  return '${two(minutes ~/ 60)}:${two(minutes % 60)}';
}

String formatDateTime(DateTime time) =>
    '${formatDate(time)}, ${formatClock(time.hour * 60 + time.minute)}';

String formatAge(DateTime time, DateTime now) {
  final Duration age = now.difference(time);
  if (age.inMinutes < 1) {
    return 'just now';
  }
  if (age.inMinutes < 60) {
    return '${age.inMinutes} min ago';
  }
  if (age.inHours < 48) {
    return '${age.inHours} h ago';
  }
  return '${age.inDays} days ago';
}

String? deadlineText(Job job, DateTime now) => switch (job.daysLeft(now)) {
  null => null,
  < 0 => 'Deadline passed',
  0 => 'Closes today',
  1 => 'Closes tomorrow',
  final int days => 'Closes in $days days',
};

String placesText(List<String> places) => places.isEmpty
    ? 'Place not stated'
    : places
          .map(
            (String p) =>
                p == unknownPlace ? 'Place not stated' : placeLabels[p] ?? p,
          )
          .join(', ');

String salaryText(Salary salary) {
  String number(double value) {
    final String digits = value.round().toString();
    return digits.replaceAllMapped(RegExp(r'\B(?=(\d{3})+$)'), (_) => ',');
  }

  final double? min = salary.min;
  final double? max = salary.max;
  final String amount = switch ((min, max)) {
    (final double a?, final double b?) when a != b =>
      '${number(a)}–${number(b)}',
    (final double a?, _) => number(a),
    (_, final double b?) => 'up to ${number(b)}',
    _ => '',
  };
  return <String>[
    amount,
    ?salary.currency,
    if (salary.net case final bool net) net ? 'net' : 'gross',
    if (salary.period case final String period) 'per $period',
  ].where((String s) => s.isNotEmpty).join(' ');
}

/// Job text is shown as published, or in Latin script if the user asked for that (FR-37).
String display(String text, AppSettings settings) =>
    settings.transliterate ? toLatin(text) : text;

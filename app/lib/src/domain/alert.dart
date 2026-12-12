/// The alert decision made on the phone (prd.md §8.5), plus quiet hours and digest timing.
/// Pure functions, so the background check now and the FCM handler (M4) share them.
library;

import 'job.dart';
import 'settings.dart';

enum SkipReason {
  alreadyShown,
  hidden,
  closed,
  placeOff,
  categoryOff,
  typeOff,
  tierOff,
}

sealed class AlertDecision {
  const AlertDecision();
}

class SkipAlert extends AlertDecision {
  const SkipAlert(this.reason);
  final SkipReason reason;
}

/// Show now, with sound or silently.
class ShowAlert extends AlertDecision {
  const ShowAlert(this.mode);
  final AlertMode mode;
}

/// Quiet hours: keep it for the morning digest.
class HoldAlert extends AlertDecision {
  const HoldAlert(this.mode);
  final AlertMode mode;
}

/// Quiet hours run from [AppSettings.quietStart] up to, not including, [AppSettings.quietEnd],
/// possibly over midnight. Equal times switch them off.
bool isQuiet(DateTime time, AppSettings settings) {
  final int minute = time.hour * 60 + time.minute;
  final int start = settings.quietStart;
  final int end = settings.quietEnd;
  if (start == end) {
    return false;
  }
  return start < end
      ? minute >= start && minute < end
      : minute >= start || minute < end;
}

/// The first digest time after [heldAt].
DateTime nextDigestAfter(DateTime heldAt, AppSettings settings) {
  DateTime digest(int dayOffset) => DateTime(
    heldAt.year,
    heldAt.month,
    heldAt.day + dayOffset,
    settings.digestTime ~/ 60,
    settings.digestTime % 60,
  );
  final DateTime today = digest(0);
  return today.isAfter(heldAt) ? today : digest(1);
}

bool digestDue(DateTime oldestHeldAt, DateTime now, AppSettings settings) =>
    !isQuiet(now, settings) &&
    !now.isBefore(nextDigestAfter(oldestHeldAt, settings));

AlertDecision decideAlert(
  Job job,
  AppSettings settings, {
  required bool alreadyShown,
  required bool hidden,
  required DateTime now,
}) {
  if (alreadyShown) {
    return const SkipAlert(SkipReason.alreadyShown);
  }
  if (hidden) {
    return const SkipAlert(SkipReason.hidden);
  }
  if (!job.isOpen || job.isExpired(now)) {
    return const SkipAlert(SkipReason.closed);
  }
  // A job in several places alerts while at least one of them is on. A job whose place is
  // unknown (a programme, say) cannot be switched off by place.
  final Iterable<String> known = job.places.where((p) => p != unknownPlace);
  if (known.isNotEmpty && known.every(settings.disabledPlaces.contains)) {
    return const SkipAlert(SkipReason.placeOff);
  }
  if (settings.disabledCategories.contains(job.category)) {
    return const SkipAlert(SkipReason.categoryOff);
  }
  if (settings.disabledTypes.contains(job.opportunityType)) {
    return const SkipAlert(SkipReason.typeOff);
  }
  final AlertMode mode = settings.modeFor(job.tier);
  if (mode == AlertMode.off) {
    return const SkipAlert(SkipReason.tierOff);
  }
  return isQuiet(now, settings) ? HoldAlert(mode) : ShowAlert(mode);
}

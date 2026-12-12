/// Alert switches, quiet hours, reminders, your stack and display options (FR-27, FR-39).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../domain/job.dart';
import '../domain/settings.dart';
import '../domain/tracking.dart';
import '../providers.dart';
import 'format.dart';
import 'widgets.dart';

/// A copy of [set] with [value] added or removed.
Set<T> _toggled<T>(Set<T> set, T value, {required bool member}) =>
    member ? <T>{...set, value} : set.difference(<T>{value});

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppSettings settings = ref.watch(currentSettingsProvider);
    final HiddenJobs hidden =
        ref.watch(hiddenProvider).value ?? const HiddenJobs();
    Future<void> save(AppSettings next) =>
        ref.read(storeProvider).saveSettings(next);

    Widget time(String label, int minutes, AppSettings Function(int) change) =>
        ListTile(
          title: Text(label),
          trailing: Text(formatClock(minutes)),
          onTap: () async {
            final TimeOfDay? picked = await showTimePicker(
              context: context,
              initialTime: TimeOfDay(hour: minutes ~/ 60, minute: minutes % 60),
            );
            if (picked != null) {
              await save(change(picked.hour * 60 + picked.minute));
            }
          },
        );

    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        padding: const EdgeInsets.only(bottom: 32),
        children: <Widget>[
          const SectionHeader('Alerts by tier'),
          for (final Tier tier in alertingTiers)
            ListTile(
              title: Text(tier.label),
              trailing: DropdownButton<AlertMode>(
                key: ValueKey<String>('mode-${tier.wire}'),
                value: settings.modeFor(tier),
                items: <DropdownMenuItem<AlertMode>>[
                  for (final AlertMode mode in AlertMode.values)
                    DropdownMenuItem<AlertMode>(
                      value: mode,
                      child: Text(mode.label),
                    ),
                ],
                onChanged: (AlertMode? mode) => save(
                  settings.copyWith(
                    tierModes: <Tier, AlertMode>{
                      ...settings.tierModes,
                      tier: mode ?? settings.modeFor(tier),
                    },
                  ),
                ),
              ),
            ),
          ListTile(
            title: const Text('Allow notifications'),
            subtitle: const Text('Android asks once on Android 13 and newer.'),
            trailing: const Icon(Icons.notifications_outlined),
            onTap: () async {
              final ScaffoldMessengerState messenger = ScaffoldMessenger.of(
                context,
              );
              final bool granted = await ref.read(permissionRequestProvider)();
              messenger.showSnackBar(
                SnackBar(
                  content: Text(
                    granted
                        ? 'Notifications are allowed.'
                        : 'Not allowed. Turn them on in Android settings.',
                  ),
                ),
              );
            },
          ),
          const SectionHeader('Places'),
          for (final MapEntry<String, String> place in placeLabels.entries)
            SwitchListTile(
              title: Text(place.value),
              value: !settings.disabledPlaces.contains(place.key),
              onChanged: (bool on) => save(
                settings.copyWith(
                  disabledPlaces: _toggled(
                    settings.disabledPlaces,
                    place.key,
                    member: !on,
                  ),
                ),
              ),
            ),
          const SectionHeader('Job types'),
          for (final JobCategory category in JobCategory.values)
            SwitchListTile(
              title: Text(category.label),
              value: !settings.disabledCategories.contains(category),
              onChanged: (bool on) => save(
                settings.copyWith(
                  disabledCategories: _toggled(
                    settings.disabledCategories,
                    category,
                    member: !on,
                  ),
                ),
              ),
            ),
          const SectionHeader('Opportunity types'),
          for (final OpportunityType type in OpportunityType.values)
            SwitchListTile(
              title: Text(type.label),
              value: !settings.disabledTypes.contains(type),
              onChanged: (bool on) => save(
                settings.copyWith(
                  disabledTypes: _toggled(
                    settings.disabledTypes,
                    type,
                    member: !on,
                  ),
                ),
              ),
            ),
          const SectionHeader('Quiet hours'),
          time(
            'Quiet from',
            settings.quietStart,
            (int m) => settings.copyWith(quietStart: m),
          ),
          time(
            'Quiet until',
            settings.quietEnd,
            (int m) => settings.copyWith(quietEnd: m),
          ),
          time(
            'Morning digest',
            settings.digestTime,
            (int m) => settings.copyWith(digestTime: m),
          ),
          const SectionHeader('Deadline reminders'),
          ListTile(
            title: const Text('Remind me before a saved job closes'),
            trailing: DropdownButton<int>(
              value: settings.reminderDays.clamp(1, 7),
              items: <DropdownMenuItem<int>>[
                for (int days = 1; days <= 7; days++)
                  DropdownMenuItem<int>(
                    value: days,
                    child: Text(days == 1 ? '1 day' : '$days days'),
                  ),
              ],
              onChanged: (int? days) =>
                  save(settings.copyWith(reminderDays: days)),
            ),
          ),
          const SectionHeader('Your stack'),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Wrap(
              spacing: 6,
              children: <Widget>[
                for (final String tag in knownStackTags)
                  FilterChip(
                    label: Text(tag),
                    selected: settings.stackTags.contains(tag),
                    onSelected: (bool on) => save(
                      settings.copyWith(
                        stackTags: _toggled(
                          settings.stackTags,
                          tag,
                          member: on,
                        ),
                      ),
                    ),
                  ),
              ],
            ),
          ),
          const Padding(
            padding: EdgeInsets.fromLTRB(16, 4, 16, 0),
            child: Text('Your stack only changes the order; it hides nothing.'),
          ),
          const SectionHeader('Display'),
          SwitchListTile(
            title: const Text('Show Cyrillic job text in Latin'),
            value: settings.transliterate,
            onChanged: (bool on) => save(settings.copyWith(transliterate: on)),
          ),
          ListTile(
            title: const Text('Theme'),
            trailing: DropdownButton<AppThemeChoice>(
              value: settings.theme,
              items: <DropdownMenuItem<AppThemeChoice>>[
                for (final AppThemeChoice theme in AppThemeChoice.values)
                  DropdownMenuItem<AppThemeChoice>(
                    value: theme,
                    child: Text(theme.label),
                  ),
              ],
              onChanged: (AppThemeChoice? theme) =>
                  save(settings.copyWith(theme: theme)),
            ),
          ),
          const SectionHeader('Hidden jobs'),
          ListTile(
            title: Text('${hidden.ids.length} hidden'),
            trailing: TextButton(
              onPressed: hidden.ids.isEmpty
                  ? null
                  : () => ref.read(storeProvider).unhideAll(),
              child: const Text('Restore all'),
            ),
          ),
        ],
      ),
    );
  }
}

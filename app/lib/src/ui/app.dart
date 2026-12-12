/// The app shell: routes, theme, and refreshing when the app is opened or resumed (FR-30).
library;

import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../domain/settings.dart';
import '../providers.dart';
import 'detail_screen.dart';
import 'home_screen.dart';
import 'pipeline_screen.dart';
import 'settings_screen.dart';
import 'status_screen.dart';

/// Coming back after this long counts as a new visit.
const Duration newVisitAfter = Duration(minutes: 30);

GoRouter createRouter({String initialLocation = '/'}) => GoRouter(
  initialLocation: initialLocation,
  routes: <RouteBase>[
    GoRoute(
      path: '/',
      builder: (_, _) => const HomeScreen(),
      // Nested, so "back" from any screen returns to Home, also after a notification tap.
      routes: <RouteBase>[
        GoRoute(
          path: 'job/:id',
          builder: (_, GoRouterState state) =>
              DetailScreen(jobId: state.pathParameters['id']!),
        ),
        GoRoute(path: 'pipeline', builder: (_, _) => const PipelineScreen()),
        GoRoute(path: 'status', builder: (_, _) => const StatusScreen()),
        GoRoute(path: 'settings', builder: (_, _) => const SettingsScreen()),
      ],
    ),
  ],
);

class JobRadarApp extends ConsumerStatefulWidget {
  const JobRadarApp({super.key, required this.router});

  final GoRouter router;

  @override
  ConsumerState<JobRadarApp> createState() => _JobRadarAppState();
}

class _JobRadarAppState extends ConsumerState<JobRadarApp> {
  late final AppLifecycleListener _lifecycle;
  DateTime? _leftAt;

  @override
  void initState() {
    super.initState();
    _lifecycle = AppLifecycleListener(
      onHide: () => _leftAt = ref.read(clockProvider)(),
      onShow: _resume,
    );
    WidgetsBinding.instance.addPostFrameCallback(
      (_) => unawaited(_start(newVisit: true)),
    );
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  void _resume() {
    final DateTime? left = _leftAt;
    final bool newVisit =
        left != null &&
        ref.read(clockProvider)().difference(left) >= newVisitAfter;
    unawaited(_start(newVisit: newVisit));
  }

  Future<void> _start({required bool newVisit}) async {
    if (newVisit) {
      await ref.read(lastVisitProvider.notifier).startVisit();
    }
    if (mounted) {
      await ref.read(refreshProvider.notifier).refresh();
    }
  }

  ThemeData _theme(Brightness brightness) => ThemeData(
    colorScheme: ColorScheme.fromSeed(
      seedColor: const Color(0xFF00696B),
      brightness: brightness,
    ),
  );

  @override
  Widget build(BuildContext context) {
    final AppThemeChoice theme = ref.watch(currentSettingsProvider).theme;
    return MaterialApp.router(
      title: 'JobRadar',
      routerConfig: widget.router,
      theme: _theme(Brightness.light),
      darkTheme: _theme(Brightness.dark),
      themeMode: switch (theme) {
        AppThemeChoice.system => ThemeMode.system,
        AppThemeChoice.light => ThemeMode.light,
        AppThemeChoice.dark => ThemeMode.dark,
      },
    );
  }
}

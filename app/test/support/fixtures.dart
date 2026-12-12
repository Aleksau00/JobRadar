/// Shared test data and fakes. Nothing here touches the network or the device.
library;

import 'dart:convert';

import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:jobradar/src/data/database.dart';
import 'package:jobradar/src/domain/job.dart';
import 'package:jobradar/src/services/notifier.dart';
import 'package:jobradar/src/services/platform.dart';

/// A Saturday at noon: daytime, so nothing is held by quiet hours.
final DateTime noon = DateTime(2026, 12, 12, 12);

String iso(DateTime time) => time.toIso8601String();

JsonMap jobJson({
  String id = 'helloworld-1',
  String title = 'Junior Java Developer',
  String employer = 'Acme',
  String sector = 'private',
  List<String> places = const <String>['novi-sad'],
  String? category = 'dev',
  String level = 'junior',
  String tier = 'core',
  String opportunityType = 'job',
  String? deadline,
  DateTime? firstSeen,
  DateTime? updated,
  String status = 'open',
  List<String> tags = const <String>['java'],
  String snippet = 'We are hiring.',
  Map<String, Object?>? salary,
}) {
  final DateTime seen = firstSeen ?? noon.subtract(const Duration(hours: 1));
  return <String, Object?>{
    'id': id,
    'title': title,
    'employer': employer,
    'sector': sector,
    'places': places,
    'category': category,
    'level': level,
    'required_years': null,
    'tier': tier,
    'opportunity_type': opportunityType,
    'employment_type': 'full_time',
    'work_mode': 'hybrid',
    'salary': salary,
    'deadline': deadline,
    'first_seen_at': iso(seen),
    'last_seen_at': iso(noon),
    'updated_at': iso(updated ?? seen),
    'status': status,
    'sources': <Map<String, String>>[
      <String, String>{
        'source': 'helloworld',
        'url': 'https://example.com/$id',
        'source_id': id,
      },
    ],
    'snippet': snippet,
    'tags': tags,
    'score': 3.0,
    'match_reasons': <String>['title:junior', 'place:novi-sad'],
    'pushed': false,
  };
}

Job makeJob({
  String id = 'helloworld-1',
  String title = 'Junior Java Developer',
  List<String> places = const <String>['novi-sad'],
  String? category = 'dev',
  String tier = 'core',
  String opportunityType = 'job',
  String? deadline,
  DateTime? firstSeen,
  String status = 'open',
  List<String> tags = const <String>['java'],
}) => Job.tryParse(
  jobJson(
    id: id,
    title: title,
    places: places,
    category: category,
    tier: tier,
    opportunityType: opportunityType,
    deadline: deadline,
    firstSeen: firstSeen,
    status: status,
    tags: tags,
  ),
)!;

String feedJson(List<JsonMap> jobs, {DateTime? generatedAt}) =>
    jsonEncode(<String, Object?>{
      'schema_version': 1,
      'generated_at': iso(generatedAt ?? noon),
      'jobs': jobs,
    });

String metaJson({DateTime? generatedAt}) => jsonEncode(<String, Object?>{
  'schema_version': 1,
  'generated_at': iso(generatedAt ?? noon),
  'run_url': 'https://example.com/run',
  'sources': <String, Object?>{
    'helloworld': <String, Object?>{
      'last_success_at': iso(noon),
      'last_error': null,
      'items_found': 12,
      'consecutive_failures': 0,
    },
    'infostud': <String, Object?>{
      'last_success_at': null,
      'last_error': 'HTTP 503',
      'items_found': 0,
      'consecutive_failures': 3,
    },
  },
});

/// Serves the feed, meta and release from memory. Change the fields between runs.
class FakeServer {
  FakeServer({List<JsonMap>? jobs}) : jobs = jobs ?? <JsonMap>[];

  List<JsonMap> jobs;
  DateTime generatedAt = noon;
  bool offline = false;
  String? releaseTag;
  int releaseRequests = 0;

  late final http.Client client = MockClient((http.Request request) async {
    if (offline) {
      throw http.ClientException('offline', request.url);
    }
    final String path = request.url.path;
    if (path.endsWith('jobs.json')) {
      return _json(feedJson(jobs, generatedAt: generatedAt));
    }
    if (path.endsWith('meta.json')) {
      return _json(metaJson(generatedAt: generatedAt));
    }
    releaseRequests++;
    final String? tag = releaseTag;
    if (tag == null) {
      return http.Response('{}', 404);
    }
    return _json(
      jsonEncode(<String, Object?>{
        'tag_name': tag,
        'assets': <Map<String, String>>[
          <String, String>{
            'browser_download_url': 'https://example.com/jobradar.apk',
          },
        ],
      }),
    );
  });

  static http.Response _json(String body) =>
      http.Response.bytes(utf8.encode(body), 200);
}

class FakeNotifier implements Notifier {
  final List<AppNotification> shown = <AppNotification>[];

  @override
  Future<void> show(AppNotification notification) async =>
      shown.add(notification);

  @override
  Future<Map<int, String>> groupLines(String groupKey) async => <int, String>{
    for (final AppNotification n in shown)
      if (n.groupKey == groupKey && !n.groupSummary) n.id: n.body,
  };
}

class FakePlatform implements PlatformActions {
  final List<String> openedInApp = <String>[];
  final List<String> openedExternal = <String>[];
  final List<String> shared = <String>[];

  @override
  Future<bool> openInApp(String url) async {
    openedInApp.add(url);
    return true;
  }

  @override
  Future<bool> openExternal(String url) async {
    openedExternal.add(url);
    return true;
  }

  @override
  Future<void> share(String text) async => shared.add(text);
}

/// A fresh in-memory database. Streams close at once, so widget tests leave no pending timers.
AppDatabase testDatabase() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
  return AppDatabase(
    DatabaseConnection(
      NativeDatabase.memory(),
      closeStreamsSynchronously: true,
    ),
  );
}

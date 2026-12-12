/// The two things fetched from the network: the public feed and the latest GitHub release.
library;

import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config.dart';
import '../domain/job.dart';

class FeedDownload {
  const FeedDownload({
    required this.feed,
    required this.feedJson,
    required this.metaJson,
  });

  final Feed feed;
  final String feedJson;

  /// Null when `meta.json` could not be read; the jobs are still worth keeping.
  final String? metaJson;
}

class ReleaseInfo {
  const ReleaseInfo({required this.version, required this.url});

  factory ReleaseInfo.fromJson(Object? json) {
    if (json case {'version': final String version, 'url': final String url}) {
      return ReleaseInfo(version: version, url: url);
    }
    throw const FormatException('Bad release record');
  }

  final String version;

  /// The APK download, or the release page when no APK is attached.
  final String url;

  Map<String, String> toJson() => <String, String>{
    'version': version,
    'url': url,
  };
}

String encodeRelease(ReleaseInfo release) => jsonEncode(release.toJson());

ReleaseInfo? decodeRelease(String? raw) =>
    raw == null ? null : ReleaseInfo.fromJson(jsonDecode(raw));

class Remote {
  Remote(this.client);

  final http.Client client;

  static const Duration _timeout = Duration(seconds: 20);

  Future<String> _get(Uri uri) async {
    final http.Response response = await client
        .get(uri, headers: <String, String>{'User-Agent': userAgent})
        .timeout(_timeout);
    if (response.statusCode != 200) {
      throw http.ClientException('HTTP ${response.statusCode}', uri);
    }
    // The feed is UTF-8; `response.body` would guess Latin-1 without a charset header.
    return utf8.decode(response.bodyBytes);
  }

  Future<FeedDownload> fetchFeed() async {
    final String feedJson = await _get(Uri.parse('$feedBaseUrl/jobs.json'));
    final Feed feed = Feed.fromJson(jsonDecode(feedJson));
    String? metaJson;
    try {
      metaJson = await _get(Uri.parse('$feedBaseUrl/meta.json'));
      FeedMeta.fromJson(jsonDecode(metaJson));
    } on Exception {
      metaJson = null;
    }
    return FeedDownload(feed: feed, feedJson: feedJson, metaJson: metaJson);
  }

  /// The latest published release, or null when there is none yet.
  Future<ReleaseInfo?> latestRelease() async {
    final Object? json;
    try {
      json = jsonDecode(await _get(Uri.parse(latestReleaseApiUrl)));
    } on http.ClientException catch (error) {
      if (error.message == 'HTTP 404') {
        return null;
      }
      rethrow;
    }
    if (json is! Map<String, Object?> || json['tag_name'] is! String) {
      throw const FormatException('Unexpected release response');
    }
    String? apk;
    if (json['assets'] case final List<Object?> assets) {
      for (final Object? asset in assets) {
        if (asset case {'browser_download_url': final String url}
            when url.endsWith('.apk')) {
          apk = url;
        }
      }
    }
    final String page = '$repositoryUrl/releases/latest';
    return ReleaseInfo(version: json['tag_name']! as String, url: apk ?? page);
  }
}

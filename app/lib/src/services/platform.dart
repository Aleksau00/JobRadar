/// Opening links and sharing, behind an interface so widget tests need no plugins.
library;

import 'package:share_plus/share_plus.dart';
import 'package:url_launcher/url_launcher.dart';

abstract interface class PlatformActions {
  /// An ad in Android Custom Tabs (FR-25).
  Future<bool> openInApp(String url);

  /// A download or a GitHub page in the browser.
  Future<bool> openExternal(String url);

  Future<void> share(String text);
}

/// Links come from the feed, which is built from other people's pages: only open web links.
Uri? webUri(String url) {
  final Uri? uri = Uri.tryParse(url);
  return uri != null &&
          (uri.scheme == 'https' || uri.scheme == 'http') &&
          uri.host.isNotEmpty
      ? uri
      : null;
}

class DevicePlatformActions implements PlatformActions {
  const DevicePlatformActions();

  Future<bool> _open(String url, LaunchMode mode) async {
    final Uri? uri = webUri(url);
    return uri != null && await launchUrl(uri, mode: mode);
  }

  @override
  Future<bool> openInApp(String url) => _open(url, LaunchMode.inAppBrowserView);

  @override
  Future<bool> openExternal(String url) =>
      _open(url, LaunchMode.externalApplication);

  @override
  Future<void> share(String text) async {
    await SharePlus.instance.share(ShareParams(text: text));
  }
}

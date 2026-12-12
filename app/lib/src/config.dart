/// Fixed addresses of the public repository the app reads from. None of them is secret.
library;

const String appName = 'JobRadar';
const String repositorySlug = 'Aleksau00/JobRadar';
const String feedBaseUrl = 'https://aleksau00.github.io/JobRadar';
const String repositoryUrl = 'https://github.com/$repositorySlug';
const String latestReleaseApiUrl =
    'https://api.github.com/repos/$repositorySlug/releases/latest';
const String userAgent = 'JobRadar-app (+$repositoryUrl)';

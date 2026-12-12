// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'database.dart';

// ignore_for_file: type=lint
class $TrackedRowsTable extends TrackedRows
    with TableInfo<$TrackedRowsTable, TrackedRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $TrackedRowsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _jobIdMeta = const VerificationMeta('jobId');
  @override
  late final GeneratedColumn<String> jobId = GeneratedColumn<String>(
    'job_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _snapshotJsonMeta = const VerificationMeta(
    'snapshotJson',
  );
  @override
  late final GeneratedColumn<String> snapshotJson = GeneratedColumn<String>(
    'snapshot_json',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _stageMeta = const VerificationMeta('stage');
  @override
  late final GeneratedColumn<String> stage = GeneratedColumn<String>(
    'stage',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _stageDatesJsonMeta = const VerificationMeta(
    'stageDatesJson',
  );
  @override
  late final GeneratedColumn<String> stageDatesJson = GeneratedColumn<String>(
    'stage_dates_json',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _notesMeta = const VerificationMeta('notes');
  @override
  late final GeneratedColumn<String> notes = GeneratedColumn<String>(
    'notes',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
    defaultValue: const Constant(''),
  );
  @override
  List<GeneratedColumn> get $columns => [
    jobId,
    snapshotJson,
    stage,
    stageDatesJson,
    notes,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'tracked_rows';
  @override
  VerificationContext validateIntegrity(
    Insertable<TrackedRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('job_id')) {
      context.handle(
        _jobIdMeta,
        jobId.isAcceptableOrUnknown(data['job_id']!, _jobIdMeta),
      );
    } else if (isInserting) {
      context.missing(_jobIdMeta);
    }
    if (data.containsKey('snapshot_json')) {
      context.handle(
        _snapshotJsonMeta,
        snapshotJson.isAcceptableOrUnknown(
          data['snapshot_json']!,
          _snapshotJsonMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_snapshotJsonMeta);
    }
    if (data.containsKey('stage')) {
      context.handle(
        _stageMeta,
        stage.isAcceptableOrUnknown(data['stage']!, _stageMeta),
      );
    } else if (isInserting) {
      context.missing(_stageMeta);
    }
    if (data.containsKey('stage_dates_json')) {
      context.handle(
        _stageDatesJsonMeta,
        stageDatesJson.isAcceptableOrUnknown(
          data['stage_dates_json']!,
          _stageDatesJsonMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_stageDatesJsonMeta);
    }
    if (data.containsKey('notes')) {
      context.handle(
        _notesMeta,
        notes.isAcceptableOrUnknown(data['notes']!, _notesMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {jobId};
  @override
  TrackedRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return TrackedRow(
      jobId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}job_id'],
      )!,
      snapshotJson: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}snapshot_json'],
      )!,
      stage: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}stage'],
      )!,
      stageDatesJson: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}stage_dates_json'],
      )!,
      notes: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}notes'],
      )!,
    );
  }

  @override
  $TrackedRowsTable createAlias(String alias) {
    return $TrackedRowsTable(attachedDatabase, alias);
  }
}

class TrackedRow extends DataClass implements Insertable<TrackedRow> {
  final String jobId;
  final String snapshotJson;
  final String stage;
  final String stageDatesJson;
  final String notes;
  const TrackedRow({
    required this.jobId,
    required this.snapshotJson,
    required this.stage,
    required this.stageDatesJson,
    required this.notes,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['job_id'] = Variable<String>(jobId);
    map['snapshot_json'] = Variable<String>(snapshotJson);
    map['stage'] = Variable<String>(stage);
    map['stage_dates_json'] = Variable<String>(stageDatesJson);
    map['notes'] = Variable<String>(notes);
    return map;
  }

  TrackedRowsCompanion toCompanion(bool nullToAbsent) {
    return TrackedRowsCompanion(
      jobId: Value(jobId),
      snapshotJson: Value(snapshotJson),
      stage: Value(stage),
      stageDatesJson: Value(stageDatesJson),
      notes: Value(notes),
    );
  }

  factory TrackedRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return TrackedRow(
      jobId: serializer.fromJson<String>(json['jobId']),
      snapshotJson: serializer.fromJson<String>(json['snapshotJson']),
      stage: serializer.fromJson<String>(json['stage']),
      stageDatesJson: serializer.fromJson<String>(json['stageDatesJson']),
      notes: serializer.fromJson<String>(json['notes']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'jobId': serializer.toJson<String>(jobId),
      'snapshotJson': serializer.toJson<String>(snapshotJson),
      'stage': serializer.toJson<String>(stage),
      'stageDatesJson': serializer.toJson<String>(stageDatesJson),
      'notes': serializer.toJson<String>(notes),
    };
  }

  TrackedRow copyWith({
    String? jobId,
    String? snapshotJson,
    String? stage,
    String? stageDatesJson,
    String? notes,
  }) => TrackedRow(
    jobId: jobId ?? this.jobId,
    snapshotJson: snapshotJson ?? this.snapshotJson,
    stage: stage ?? this.stage,
    stageDatesJson: stageDatesJson ?? this.stageDatesJson,
    notes: notes ?? this.notes,
  );
  TrackedRow copyWithCompanion(TrackedRowsCompanion data) {
    return TrackedRow(
      jobId: data.jobId.present ? data.jobId.value : this.jobId,
      snapshotJson: data.snapshotJson.present
          ? data.snapshotJson.value
          : this.snapshotJson,
      stage: data.stage.present ? data.stage.value : this.stage,
      stageDatesJson: data.stageDatesJson.present
          ? data.stageDatesJson.value
          : this.stageDatesJson,
      notes: data.notes.present ? data.notes.value : this.notes,
    );
  }

  @override
  String toString() {
    return (StringBuffer('TrackedRow(')
          ..write('jobId: $jobId, ')
          ..write('snapshotJson: $snapshotJson, ')
          ..write('stage: $stage, ')
          ..write('stageDatesJson: $stageDatesJson, ')
          ..write('notes: $notes')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(jobId, snapshotJson, stage, stageDatesJson, notes);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is TrackedRow &&
          other.jobId == this.jobId &&
          other.snapshotJson == this.snapshotJson &&
          other.stage == this.stage &&
          other.stageDatesJson == this.stageDatesJson &&
          other.notes == this.notes);
}

class TrackedRowsCompanion extends UpdateCompanion<TrackedRow> {
  final Value<String> jobId;
  final Value<String> snapshotJson;
  final Value<String> stage;
  final Value<String> stageDatesJson;
  final Value<String> notes;
  final Value<int> rowid;
  const TrackedRowsCompanion({
    this.jobId = const Value.absent(),
    this.snapshotJson = const Value.absent(),
    this.stage = const Value.absent(),
    this.stageDatesJson = const Value.absent(),
    this.notes = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  TrackedRowsCompanion.insert({
    required String jobId,
    required String snapshotJson,
    required String stage,
    required String stageDatesJson,
    this.notes = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : jobId = Value(jobId),
       snapshotJson = Value(snapshotJson),
       stage = Value(stage),
       stageDatesJson = Value(stageDatesJson);
  static Insertable<TrackedRow> custom({
    Expression<String>? jobId,
    Expression<String>? snapshotJson,
    Expression<String>? stage,
    Expression<String>? stageDatesJson,
    Expression<String>? notes,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (jobId != null) 'job_id': jobId,
      if (snapshotJson != null) 'snapshot_json': snapshotJson,
      if (stage != null) 'stage': stage,
      if (stageDatesJson != null) 'stage_dates_json': stageDatesJson,
      if (notes != null) 'notes': notes,
      if (rowid != null) 'rowid': rowid,
    });
  }

  TrackedRowsCompanion copyWith({
    Value<String>? jobId,
    Value<String>? snapshotJson,
    Value<String>? stage,
    Value<String>? stageDatesJson,
    Value<String>? notes,
    Value<int>? rowid,
  }) {
    return TrackedRowsCompanion(
      jobId: jobId ?? this.jobId,
      snapshotJson: snapshotJson ?? this.snapshotJson,
      stage: stage ?? this.stage,
      stageDatesJson: stageDatesJson ?? this.stageDatesJson,
      notes: notes ?? this.notes,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (jobId.present) {
      map['job_id'] = Variable<String>(jobId.value);
    }
    if (snapshotJson.present) {
      map['snapshot_json'] = Variable<String>(snapshotJson.value);
    }
    if (stage.present) {
      map['stage'] = Variable<String>(stage.value);
    }
    if (stageDatesJson.present) {
      map['stage_dates_json'] = Variable<String>(stageDatesJson.value);
    }
    if (notes.present) {
      map['notes'] = Variable<String>(notes.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('TrackedRowsCompanion(')
          ..write('jobId: $jobId, ')
          ..write('snapshotJson: $snapshotJson, ')
          ..write('stage: $stage, ')
          ..write('stageDatesJson: $stageDatesJson, ')
          ..write('notes: $notes, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $HiddenRowsTable extends HiddenRows
    with TableInfo<$HiddenRowsTable, HiddenRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $HiddenRowsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _jobIdMeta = const VerificationMeta('jobId');
  @override
  late final GeneratedColumn<String> jobId = GeneratedColumn<String>(
    'job_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _sourceKeysJsonMeta = const VerificationMeta(
    'sourceKeysJson',
  );
  @override
  late final GeneratedColumn<String> sourceKeysJson = GeneratedColumn<String>(
    'source_keys_json',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _reasonMeta = const VerificationMeta('reason');
  @override
  late final GeneratedColumn<String> reason = GeneratedColumn<String>(
    'reason',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _hiddenAtMeta = const VerificationMeta(
    'hiddenAt',
  );
  @override
  late final GeneratedColumn<DateTime> hiddenAt = GeneratedColumn<DateTime>(
    'hidden_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    jobId,
    sourceKeysJson,
    reason,
    hiddenAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'hidden_rows';
  @override
  VerificationContext validateIntegrity(
    Insertable<HiddenRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('job_id')) {
      context.handle(
        _jobIdMeta,
        jobId.isAcceptableOrUnknown(data['job_id']!, _jobIdMeta),
      );
    } else if (isInserting) {
      context.missing(_jobIdMeta);
    }
    if (data.containsKey('source_keys_json')) {
      context.handle(
        _sourceKeysJsonMeta,
        sourceKeysJson.isAcceptableOrUnknown(
          data['source_keys_json']!,
          _sourceKeysJsonMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_sourceKeysJsonMeta);
    }
    if (data.containsKey('reason')) {
      context.handle(
        _reasonMeta,
        reason.isAcceptableOrUnknown(data['reason']!, _reasonMeta),
      );
    } else if (isInserting) {
      context.missing(_reasonMeta);
    }
    if (data.containsKey('hidden_at')) {
      context.handle(
        _hiddenAtMeta,
        hiddenAt.isAcceptableOrUnknown(data['hidden_at']!, _hiddenAtMeta),
      );
    } else if (isInserting) {
      context.missing(_hiddenAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {jobId};
  @override
  HiddenRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return HiddenRow(
      jobId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}job_id'],
      )!,
      sourceKeysJson: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}source_keys_json'],
      )!,
      reason: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}reason'],
      )!,
      hiddenAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}hidden_at'],
      )!,
    );
  }

  @override
  $HiddenRowsTable createAlias(String alias) {
    return $HiddenRowsTable(attachedDatabase, alias);
  }
}

class HiddenRow extends DataClass implements Insertable<HiddenRow> {
  final String jobId;

  /// JSON list of `source:source_id`, so a re-merged job with a new id stays hidden.
  final String sourceKeysJson;
  final String reason;
  final DateTime hiddenAt;
  const HiddenRow({
    required this.jobId,
    required this.sourceKeysJson,
    required this.reason,
    required this.hiddenAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['job_id'] = Variable<String>(jobId);
    map['source_keys_json'] = Variable<String>(sourceKeysJson);
    map['reason'] = Variable<String>(reason);
    map['hidden_at'] = Variable<DateTime>(hiddenAt);
    return map;
  }

  HiddenRowsCompanion toCompanion(bool nullToAbsent) {
    return HiddenRowsCompanion(
      jobId: Value(jobId),
      sourceKeysJson: Value(sourceKeysJson),
      reason: Value(reason),
      hiddenAt: Value(hiddenAt),
    );
  }

  factory HiddenRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return HiddenRow(
      jobId: serializer.fromJson<String>(json['jobId']),
      sourceKeysJson: serializer.fromJson<String>(json['sourceKeysJson']),
      reason: serializer.fromJson<String>(json['reason']),
      hiddenAt: serializer.fromJson<DateTime>(json['hiddenAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'jobId': serializer.toJson<String>(jobId),
      'sourceKeysJson': serializer.toJson<String>(sourceKeysJson),
      'reason': serializer.toJson<String>(reason),
      'hiddenAt': serializer.toJson<DateTime>(hiddenAt),
    };
  }

  HiddenRow copyWith({
    String? jobId,
    String? sourceKeysJson,
    String? reason,
    DateTime? hiddenAt,
  }) => HiddenRow(
    jobId: jobId ?? this.jobId,
    sourceKeysJson: sourceKeysJson ?? this.sourceKeysJson,
    reason: reason ?? this.reason,
    hiddenAt: hiddenAt ?? this.hiddenAt,
  );
  HiddenRow copyWithCompanion(HiddenRowsCompanion data) {
    return HiddenRow(
      jobId: data.jobId.present ? data.jobId.value : this.jobId,
      sourceKeysJson: data.sourceKeysJson.present
          ? data.sourceKeysJson.value
          : this.sourceKeysJson,
      reason: data.reason.present ? data.reason.value : this.reason,
      hiddenAt: data.hiddenAt.present ? data.hiddenAt.value : this.hiddenAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('HiddenRow(')
          ..write('jobId: $jobId, ')
          ..write('sourceKeysJson: $sourceKeysJson, ')
          ..write('reason: $reason, ')
          ..write('hiddenAt: $hiddenAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(jobId, sourceKeysJson, reason, hiddenAt);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is HiddenRow &&
          other.jobId == this.jobId &&
          other.sourceKeysJson == this.sourceKeysJson &&
          other.reason == this.reason &&
          other.hiddenAt == this.hiddenAt);
}

class HiddenRowsCompanion extends UpdateCompanion<HiddenRow> {
  final Value<String> jobId;
  final Value<String> sourceKeysJson;
  final Value<String> reason;
  final Value<DateTime> hiddenAt;
  final Value<int> rowid;
  const HiddenRowsCompanion({
    this.jobId = const Value.absent(),
    this.sourceKeysJson = const Value.absent(),
    this.reason = const Value.absent(),
    this.hiddenAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  HiddenRowsCompanion.insert({
    required String jobId,
    required String sourceKeysJson,
    required String reason,
    required DateTime hiddenAt,
    this.rowid = const Value.absent(),
  }) : jobId = Value(jobId),
       sourceKeysJson = Value(sourceKeysJson),
       reason = Value(reason),
       hiddenAt = Value(hiddenAt);
  static Insertable<HiddenRow> custom({
    Expression<String>? jobId,
    Expression<String>? sourceKeysJson,
    Expression<String>? reason,
    Expression<DateTime>? hiddenAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (jobId != null) 'job_id': jobId,
      if (sourceKeysJson != null) 'source_keys_json': sourceKeysJson,
      if (reason != null) 'reason': reason,
      if (hiddenAt != null) 'hidden_at': hiddenAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  HiddenRowsCompanion copyWith({
    Value<String>? jobId,
    Value<String>? sourceKeysJson,
    Value<String>? reason,
    Value<DateTime>? hiddenAt,
    Value<int>? rowid,
  }) {
    return HiddenRowsCompanion(
      jobId: jobId ?? this.jobId,
      sourceKeysJson: sourceKeysJson ?? this.sourceKeysJson,
      reason: reason ?? this.reason,
      hiddenAt: hiddenAt ?? this.hiddenAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (jobId.present) {
      map['job_id'] = Variable<String>(jobId.value);
    }
    if (sourceKeysJson.present) {
      map['source_keys_json'] = Variable<String>(sourceKeysJson.value);
    }
    if (reason.present) {
      map['reason'] = Variable<String>(reason.value);
    }
    if (hiddenAt.present) {
      map['hidden_at'] = Variable<DateTime>(hiddenAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('HiddenRowsCompanion(')
          ..write('jobId: $jobId, ')
          ..write('sourceKeysJson: $sourceKeysJson, ')
          ..write('reason: $reason, ')
          ..write('hiddenAt: $hiddenAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ShownRowsTable extends ShownRows
    with TableInfo<$ShownRowsTable, ShownRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ShownRowsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _jobIdMeta = const VerificationMeta('jobId');
  @override
  late final GeneratedColumn<String> jobId = GeneratedColumn<String>(
    'job_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _modeMeta = const VerificationMeta('mode');
  @override
  late final GeneratedColumn<String> mode = GeneratedColumn<String>(
    'mode',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _shownAtMeta = const VerificationMeta(
    'shownAt',
  );
  @override
  late final GeneratedColumn<DateTime> shownAt = GeneratedColumn<DateTime>(
    'shown_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [jobId, mode, shownAt];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'shown_rows';
  @override
  VerificationContext validateIntegrity(
    Insertable<ShownRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('job_id')) {
      context.handle(
        _jobIdMeta,
        jobId.isAcceptableOrUnknown(data['job_id']!, _jobIdMeta),
      );
    } else if (isInserting) {
      context.missing(_jobIdMeta);
    }
    if (data.containsKey('mode')) {
      context.handle(
        _modeMeta,
        mode.isAcceptableOrUnknown(data['mode']!, _modeMeta),
      );
    } else if (isInserting) {
      context.missing(_modeMeta);
    }
    if (data.containsKey('shown_at')) {
      context.handle(
        _shownAtMeta,
        shownAt.isAcceptableOrUnknown(data['shown_at']!, _shownAtMeta),
      );
    } else if (isInserting) {
      context.missing(_shownAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {jobId};
  @override
  ShownRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ShownRow(
      jobId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}job_id'],
      )!,
      mode: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}mode'],
      )!,
      shownAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}shown_at'],
      )!,
    );
  }

  @override
  $ShownRowsTable createAlias(String alias) {
    return $ShownRowsTable(attachedDatabase, alias);
  }
}

class ShownRow extends DataClass implements Insertable<ShownRow> {
  final String jobId;

  /// `sound`, `silent`, `seen` (opened in the app) or `baseline` (present at first start).
  final String mode;
  final DateTime shownAt;
  const ShownRow({
    required this.jobId,
    required this.mode,
    required this.shownAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['job_id'] = Variable<String>(jobId);
    map['mode'] = Variable<String>(mode);
    map['shown_at'] = Variable<DateTime>(shownAt);
    return map;
  }

  ShownRowsCompanion toCompanion(bool nullToAbsent) {
    return ShownRowsCompanion(
      jobId: Value(jobId),
      mode: Value(mode),
      shownAt: Value(shownAt),
    );
  }

  factory ShownRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ShownRow(
      jobId: serializer.fromJson<String>(json['jobId']),
      mode: serializer.fromJson<String>(json['mode']),
      shownAt: serializer.fromJson<DateTime>(json['shownAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'jobId': serializer.toJson<String>(jobId),
      'mode': serializer.toJson<String>(mode),
      'shownAt': serializer.toJson<DateTime>(shownAt),
    };
  }

  ShownRow copyWith({String? jobId, String? mode, DateTime? shownAt}) =>
      ShownRow(
        jobId: jobId ?? this.jobId,
        mode: mode ?? this.mode,
        shownAt: shownAt ?? this.shownAt,
      );
  ShownRow copyWithCompanion(ShownRowsCompanion data) {
    return ShownRow(
      jobId: data.jobId.present ? data.jobId.value : this.jobId,
      mode: data.mode.present ? data.mode.value : this.mode,
      shownAt: data.shownAt.present ? data.shownAt.value : this.shownAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ShownRow(')
          ..write('jobId: $jobId, ')
          ..write('mode: $mode, ')
          ..write('shownAt: $shownAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(jobId, mode, shownAt);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ShownRow &&
          other.jobId == this.jobId &&
          other.mode == this.mode &&
          other.shownAt == this.shownAt);
}

class ShownRowsCompanion extends UpdateCompanion<ShownRow> {
  final Value<String> jobId;
  final Value<String> mode;
  final Value<DateTime> shownAt;
  final Value<int> rowid;
  const ShownRowsCompanion({
    this.jobId = const Value.absent(),
    this.mode = const Value.absent(),
    this.shownAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ShownRowsCompanion.insert({
    required String jobId,
    required String mode,
    required DateTime shownAt,
    this.rowid = const Value.absent(),
  }) : jobId = Value(jobId),
       mode = Value(mode),
       shownAt = Value(shownAt);
  static Insertable<ShownRow> custom({
    Expression<String>? jobId,
    Expression<String>? mode,
    Expression<DateTime>? shownAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (jobId != null) 'job_id': jobId,
      if (mode != null) 'mode': mode,
      if (shownAt != null) 'shown_at': shownAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ShownRowsCompanion copyWith({
    Value<String>? jobId,
    Value<String>? mode,
    Value<DateTime>? shownAt,
    Value<int>? rowid,
  }) {
    return ShownRowsCompanion(
      jobId: jobId ?? this.jobId,
      mode: mode ?? this.mode,
      shownAt: shownAt ?? this.shownAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (jobId.present) {
      map['job_id'] = Variable<String>(jobId.value);
    }
    if (mode.present) {
      map['mode'] = Variable<String>(mode.value);
    }
    if (shownAt.present) {
      map['shown_at'] = Variable<DateTime>(shownAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ShownRowsCompanion(')
          ..write('jobId: $jobId, ')
          ..write('mode: $mode, ')
          ..write('shownAt: $shownAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $HeldRowsTable extends HeldRows with TableInfo<$HeldRowsTable, HeldRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $HeldRowsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _jobIdMeta = const VerificationMeta('jobId');
  @override
  late final GeneratedColumn<String> jobId = GeneratedColumn<String>(
    'job_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _titleMeta = const VerificationMeta('title');
  @override
  late final GeneratedColumn<String> title = GeneratedColumn<String>(
    'title',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _modeMeta = const VerificationMeta('mode');
  @override
  late final GeneratedColumn<String> mode = GeneratedColumn<String>(
    'mode',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _heldAtMeta = const VerificationMeta('heldAt');
  @override
  late final GeneratedColumn<DateTime> heldAt = GeneratedColumn<DateTime>(
    'held_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [jobId, title, mode, heldAt];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'held_rows';
  @override
  VerificationContext validateIntegrity(
    Insertable<HeldRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('job_id')) {
      context.handle(
        _jobIdMeta,
        jobId.isAcceptableOrUnknown(data['job_id']!, _jobIdMeta),
      );
    } else if (isInserting) {
      context.missing(_jobIdMeta);
    }
    if (data.containsKey('title')) {
      context.handle(
        _titleMeta,
        title.isAcceptableOrUnknown(data['title']!, _titleMeta),
      );
    } else if (isInserting) {
      context.missing(_titleMeta);
    }
    if (data.containsKey('mode')) {
      context.handle(
        _modeMeta,
        mode.isAcceptableOrUnknown(data['mode']!, _modeMeta),
      );
    } else if (isInserting) {
      context.missing(_modeMeta);
    }
    if (data.containsKey('held_at')) {
      context.handle(
        _heldAtMeta,
        heldAt.isAcceptableOrUnknown(data['held_at']!, _heldAtMeta),
      );
    } else if (isInserting) {
      context.missing(_heldAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {jobId};
  @override
  HeldRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return HeldRow(
      jobId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}job_id'],
      )!,
      title: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}title'],
      )!,
      mode: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}mode'],
      )!,
      heldAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}held_at'],
      )!,
    );
  }

  @override
  $HeldRowsTable createAlias(String alias) {
    return $HeldRowsTable(attachedDatabase, alias);
  }
}

class HeldRow extends DataClass implements Insertable<HeldRow> {
  final String jobId;
  final String title;
  final String mode;
  final DateTime heldAt;
  const HeldRow({
    required this.jobId,
    required this.title,
    required this.mode,
    required this.heldAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['job_id'] = Variable<String>(jobId);
    map['title'] = Variable<String>(title);
    map['mode'] = Variable<String>(mode);
    map['held_at'] = Variable<DateTime>(heldAt);
    return map;
  }

  HeldRowsCompanion toCompanion(bool nullToAbsent) {
    return HeldRowsCompanion(
      jobId: Value(jobId),
      title: Value(title),
      mode: Value(mode),
      heldAt: Value(heldAt),
    );
  }

  factory HeldRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return HeldRow(
      jobId: serializer.fromJson<String>(json['jobId']),
      title: serializer.fromJson<String>(json['title']),
      mode: serializer.fromJson<String>(json['mode']),
      heldAt: serializer.fromJson<DateTime>(json['heldAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'jobId': serializer.toJson<String>(jobId),
      'title': serializer.toJson<String>(title),
      'mode': serializer.toJson<String>(mode),
      'heldAt': serializer.toJson<DateTime>(heldAt),
    };
  }

  HeldRow copyWith({
    String? jobId,
    String? title,
    String? mode,
    DateTime? heldAt,
  }) => HeldRow(
    jobId: jobId ?? this.jobId,
    title: title ?? this.title,
    mode: mode ?? this.mode,
    heldAt: heldAt ?? this.heldAt,
  );
  HeldRow copyWithCompanion(HeldRowsCompanion data) {
    return HeldRow(
      jobId: data.jobId.present ? data.jobId.value : this.jobId,
      title: data.title.present ? data.title.value : this.title,
      mode: data.mode.present ? data.mode.value : this.mode,
      heldAt: data.heldAt.present ? data.heldAt.value : this.heldAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('HeldRow(')
          ..write('jobId: $jobId, ')
          ..write('title: $title, ')
          ..write('mode: $mode, ')
          ..write('heldAt: $heldAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(jobId, title, mode, heldAt);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is HeldRow &&
          other.jobId == this.jobId &&
          other.title == this.title &&
          other.mode == this.mode &&
          other.heldAt == this.heldAt);
}

class HeldRowsCompanion extends UpdateCompanion<HeldRow> {
  final Value<String> jobId;
  final Value<String> title;
  final Value<String> mode;
  final Value<DateTime> heldAt;
  final Value<int> rowid;
  const HeldRowsCompanion({
    this.jobId = const Value.absent(),
    this.title = const Value.absent(),
    this.mode = const Value.absent(),
    this.heldAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  HeldRowsCompanion.insert({
    required String jobId,
    required String title,
    required String mode,
    required DateTime heldAt,
    this.rowid = const Value.absent(),
  }) : jobId = Value(jobId),
       title = Value(title),
       mode = Value(mode),
       heldAt = Value(heldAt);
  static Insertable<HeldRow> custom({
    Expression<String>? jobId,
    Expression<String>? title,
    Expression<String>? mode,
    Expression<DateTime>? heldAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (jobId != null) 'job_id': jobId,
      if (title != null) 'title': title,
      if (mode != null) 'mode': mode,
      if (heldAt != null) 'held_at': heldAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  HeldRowsCompanion copyWith({
    Value<String>? jobId,
    Value<String>? title,
    Value<String>? mode,
    Value<DateTime>? heldAt,
    Value<int>? rowid,
  }) {
    return HeldRowsCompanion(
      jobId: jobId ?? this.jobId,
      title: title ?? this.title,
      mode: mode ?? this.mode,
      heldAt: heldAt ?? this.heldAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (jobId.present) {
      map['job_id'] = Variable<String>(jobId.value);
    }
    if (title.present) {
      map['title'] = Variable<String>(title.value);
    }
    if (mode.present) {
      map['mode'] = Variable<String>(mode.value);
    }
    if (heldAt.present) {
      map['held_at'] = Variable<DateTime>(heldAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('HeldRowsCompanion(')
          ..write('jobId: $jobId, ')
          ..write('title: $title, ')
          ..write('mode: $mode, ')
          ..write('heldAt: $heldAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $KeyValueRowsTable extends KeyValueRows
    with TableInfo<$KeyValueRowsTable, KeyValueRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $KeyValueRowsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _keyMeta = const VerificationMeta('key');
  @override
  late final GeneratedColumn<String> key = GeneratedColumn<String>(
    'key',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _valueMeta = const VerificationMeta('value');
  @override
  late final GeneratedColumn<String> value = GeneratedColumn<String>(
    'value',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [key, value];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'key_value_rows';
  @override
  VerificationContext validateIntegrity(
    Insertable<KeyValueRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('key')) {
      context.handle(
        _keyMeta,
        key.isAcceptableOrUnknown(data['key']!, _keyMeta),
      );
    } else if (isInserting) {
      context.missing(_keyMeta);
    }
    if (data.containsKey('value')) {
      context.handle(
        _valueMeta,
        value.isAcceptableOrUnknown(data['value']!, _valueMeta),
      );
    } else if (isInserting) {
      context.missing(_valueMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {key};
  @override
  KeyValueRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return KeyValueRow(
      key: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}key'],
      )!,
      value: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}value'],
      )!,
    );
  }

  @override
  $KeyValueRowsTable createAlias(String alias) {
    return $KeyValueRowsTable(attachedDatabase, alias);
  }
}

class KeyValueRow extends DataClass implements Insertable<KeyValueRow> {
  final String key;
  final String value;
  const KeyValueRow({required this.key, required this.value});
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['key'] = Variable<String>(key);
    map['value'] = Variable<String>(value);
    return map;
  }

  KeyValueRowsCompanion toCompanion(bool nullToAbsent) {
    return KeyValueRowsCompanion(key: Value(key), value: Value(value));
  }

  factory KeyValueRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return KeyValueRow(
      key: serializer.fromJson<String>(json['key']),
      value: serializer.fromJson<String>(json['value']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'key': serializer.toJson<String>(key),
      'value': serializer.toJson<String>(value),
    };
  }

  KeyValueRow copyWith({String? key, String? value}) =>
      KeyValueRow(key: key ?? this.key, value: value ?? this.value);
  KeyValueRow copyWithCompanion(KeyValueRowsCompanion data) {
    return KeyValueRow(
      key: data.key.present ? data.key.value : this.key,
      value: data.value.present ? data.value.value : this.value,
    );
  }

  @override
  String toString() {
    return (StringBuffer('KeyValueRow(')
          ..write('key: $key, ')
          ..write('value: $value')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(key, value);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is KeyValueRow &&
          other.key == this.key &&
          other.value == this.value);
}

class KeyValueRowsCompanion extends UpdateCompanion<KeyValueRow> {
  final Value<String> key;
  final Value<String> value;
  final Value<int> rowid;
  const KeyValueRowsCompanion({
    this.key = const Value.absent(),
    this.value = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  KeyValueRowsCompanion.insert({
    required String key,
    required String value,
    this.rowid = const Value.absent(),
  }) : key = Value(key),
       value = Value(value);
  static Insertable<KeyValueRow> custom({
    Expression<String>? key,
    Expression<String>? value,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (key != null) 'key': key,
      if (value != null) 'value': value,
      if (rowid != null) 'rowid': rowid,
    });
  }

  KeyValueRowsCompanion copyWith({
    Value<String>? key,
    Value<String>? value,
    Value<int>? rowid,
  }) {
    return KeyValueRowsCompanion(
      key: key ?? this.key,
      value: value ?? this.value,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (key.present) {
      map['key'] = Variable<String>(key.value);
    }
    if (value.present) {
      map['value'] = Variable<String>(value.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('KeyValueRowsCompanion(')
          ..write('key: $key, ')
          ..write('value: $value, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

abstract class _$AppDatabase extends GeneratedDatabase {
  _$AppDatabase(QueryExecutor e) : super(e);
  $AppDatabaseManager get managers => $AppDatabaseManager(this);
  late final $TrackedRowsTable trackedRows = $TrackedRowsTable(this);
  late final $HiddenRowsTable hiddenRows = $HiddenRowsTable(this);
  late final $ShownRowsTable shownRows = $ShownRowsTable(this);
  late final $HeldRowsTable heldRows = $HeldRowsTable(this);
  late final $KeyValueRowsTable keyValueRows = $KeyValueRowsTable(this);
  @override
  Iterable<TableInfo<Table, Object?>> get allTables =>
      allSchemaEntities.whereType<TableInfo<Table, Object?>>();
  @override
  List<DatabaseSchemaEntity> get allSchemaEntities => [
    trackedRows,
    hiddenRows,
    shownRows,
    heldRows,
    keyValueRows,
  ];
}

typedef $$TrackedRowsTableCreateCompanionBuilder =
    TrackedRowsCompanion Function({
      required String jobId,
      required String snapshotJson,
      required String stage,
      required String stageDatesJson,
      Value<String> notes,
      Value<int> rowid,
    });
typedef $$TrackedRowsTableUpdateCompanionBuilder =
    TrackedRowsCompanion Function({
      Value<String> jobId,
      Value<String> snapshotJson,
      Value<String> stage,
      Value<String> stageDatesJson,
      Value<String> notes,
      Value<int> rowid,
    });

class $$TrackedRowsTableFilterComposer
    extends Composer<_$AppDatabase, $TrackedRowsTable> {
  $$TrackedRowsTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get jobId => $composableBuilder(
    column: $table.jobId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get snapshotJson => $composableBuilder(
    column: $table.snapshotJson,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get stage => $composableBuilder(
    column: $table.stage,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get stageDatesJson => $composableBuilder(
    column: $table.stageDatesJson,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get notes => $composableBuilder(
    column: $table.notes,
    builder: (column) => ColumnFilters(column),
  );
}

class $$TrackedRowsTableOrderingComposer
    extends Composer<_$AppDatabase, $TrackedRowsTable> {
  $$TrackedRowsTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get jobId => $composableBuilder(
    column: $table.jobId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get snapshotJson => $composableBuilder(
    column: $table.snapshotJson,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get stage => $composableBuilder(
    column: $table.stage,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get stageDatesJson => $composableBuilder(
    column: $table.stageDatesJson,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get notes => $composableBuilder(
    column: $table.notes,
    builder: (column) => ColumnOrderings(column),
  );
}

class $$TrackedRowsTableAnnotationComposer
    extends Composer<_$AppDatabase, $TrackedRowsTable> {
  $$TrackedRowsTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get jobId =>
      $composableBuilder(column: $table.jobId, builder: (column) => column);

  GeneratedColumn<String> get snapshotJson => $composableBuilder(
    column: $table.snapshotJson,
    builder: (column) => column,
  );

  GeneratedColumn<String> get stage =>
      $composableBuilder(column: $table.stage, builder: (column) => column);

  GeneratedColumn<String> get stageDatesJson => $composableBuilder(
    column: $table.stageDatesJson,
    builder: (column) => column,
  );

  GeneratedColumn<String> get notes =>
      $composableBuilder(column: $table.notes, builder: (column) => column);
}

class $$TrackedRowsTableTableManager
    extends
        RootTableManager<
          _$AppDatabase,
          $TrackedRowsTable,
          TrackedRow,
          $$TrackedRowsTableFilterComposer,
          $$TrackedRowsTableOrderingComposer,
          $$TrackedRowsTableAnnotationComposer,
          $$TrackedRowsTableCreateCompanionBuilder,
          $$TrackedRowsTableUpdateCompanionBuilder,
          (
            TrackedRow,
            BaseReferences<_$AppDatabase, $TrackedRowsTable, TrackedRow>,
          ),
          TrackedRow,
          PrefetchHooks Function()
        > {
  $$TrackedRowsTableTableManager(_$AppDatabase db, $TrackedRowsTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$TrackedRowsTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$TrackedRowsTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$TrackedRowsTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<String> jobId = const Value.absent(),
                Value<String> snapshotJson = const Value.absent(),
                Value<String> stage = const Value.absent(),
                Value<String> stageDatesJson = const Value.absent(),
                Value<String> notes = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => TrackedRowsCompanion(
                jobId: jobId,
                snapshotJson: snapshotJson,
                stage: stage,
                stageDatesJson: stageDatesJson,
                notes: notes,
                rowid: rowid,
              ),
          createCompanionCallback:
              ({
                required String jobId,
                required String snapshotJson,
                required String stage,
                required String stageDatesJson,
                Value<String> notes = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => TrackedRowsCompanion.insert(
                jobId: jobId,
                snapshotJson: snapshotJson,
                stage: stage,
                stageDatesJson: stageDatesJson,
                notes: notes,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$TrackedRowsTable, TrackedRow>(table),
                  BaseReferences<_$AppDatabase, $TrackedRowsTable, TrackedRow>(
                    db,
                    table,
                    e,
                  ),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$TrackedRowsTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDatabase,
      $TrackedRowsTable,
      TrackedRow,
      $$TrackedRowsTableFilterComposer,
      $$TrackedRowsTableOrderingComposer,
      $$TrackedRowsTableAnnotationComposer,
      $$TrackedRowsTableCreateCompanionBuilder,
      $$TrackedRowsTableUpdateCompanionBuilder,
      (
        TrackedRow,
        BaseReferences<_$AppDatabase, $TrackedRowsTable, TrackedRow>,
      ),
      TrackedRow,
      PrefetchHooks Function()
    >;
typedef $$HiddenRowsTableCreateCompanionBuilder = HiddenRowsCompanion Function({
  required String jobId,
  required String sourceKeysJson,
  required String reason,
  required DateTime hiddenAt,
  Value<int> rowid,
});
typedef $$HiddenRowsTableUpdateCompanionBuilder = HiddenRowsCompanion Function({
  Value<String> jobId,
  Value<String> sourceKeysJson,
  Value<String> reason,
  Value<DateTime> hiddenAt,
  Value<int> rowid,
});

class $$HiddenRowsTableFilterComposer
    extends Composer<_$AppDatabase, $HiddenRowsTable> {
  $$HiddenRowsTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get jobId => $composableBuilder(
    column: $table.jobId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get sourceKeysJson => $composableBuilder(
    column: $table.sourceKeysJson,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get reason => $composableBuilder(
    column: $table.reason,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get hiddenAt => $composableBuilder(
    column: $table.hiddenAt,
    builder: (column) => ColumnFilters(column),
  );
}

class $$HiddenRowsTableOrderingComposer
    extends Composer<_$AppDatabase, $HiddenRowsTable> {
  $$HiddenRowsTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get jobId => $composableBuilder(
    column: $table.jobId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get sourceKeysJson => $composableBuilder(
    column: $table.sourceKeysJson,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get reason => $composableBuilder(
    column: $table.reason,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get hiddenAt => $composableBuilder(
    column: $table.hiddenAt,
    builder: (column) => ColumnOrderings(column),
  );
}

class $$HiddenRowsTableAnnotationComposer
    extends Composer<_$AppDatabase, $HiddenRowsTable> {
  $$HiddenRowsTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get jobId =>
      $composableBuilder(column: $table.jobId, builder: (column) => column);

  GeneratedColumn<String> get sourceKeysJson => $composableBuilder(
    column: $table.sourceKeysJson,
    builder: (column) => column,
  );

  GeneratedColumn<String> get reason =>
      $composableBuilder(column: $table.reason, builder: (column) => column);

  GeneratedColumn<DateTime> get hiddenAt =>
      $composableBuilder(column: $table.hiddenAt, builder: (column) => column);
}

class $$HiddenRowsTableTableManager
    extends
        RootTableManager<
          _$AppDatabase,
          $HiddenRowsTable,
          HiddenRow,
          $$HiddenRowsTableFilterComposer,
          $$HiddenRowsTableOrderingComposer,
          $$HiddenRowsTableAnnotationComposer,
          $$HiddenRowsTableCreateCompanionBuilder,
          $$HiddenRowsTableUpdateCompanionBuilder,
          (
            HiddenRow,
            BaseReferences<_$AppDatabase, $HiddenRowsTable, HiddenRow>,
          ),
          HiddenRow,
          PrefetchHooks Function()
        > {
  $$HiddenRowsTableTableManager(_$AppDatabase db, $HiddenRowsTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$HiddenRowsTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$HiddenRowsTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$HiddenRowsTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<String> jobId = const Value.absent(),
                Value<String> sourceKeysJson = const Value.absent(),
                Value<String> reason = const Value.absent(),
                Value<DateTime> hiddenAt = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => HiddenRowsCompanion(
                jobId: jobId,
                sourceKeysJson: sourceKeysJson,
                reason: reason,
                hiddenAt: hiddenAt,
                rowid: rowid,
              ),
          createCompanionCallback:
              ({
                required String jobId,
                required String sourceKeysJson,
                required String reason,
                required DateTime hiddenAt,
                Value<int> rowid = const Value.absent(),
              }) => HiddenRowsCompanion.insert(
                jobId: jobId,
                sourceKeysJson: sourceKeysJson,
                reason: reason,
                hiddenAt: hiddenAt,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$HiddenRowsTable, HiddenRow>(table),
                  BaseReferences<_$AppDatabase, $HiddenRowsTable, HiddenRow>(
                    db,
                    table,
                    e,
                  ),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$HiddenRowsTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDatabase,
      $HiddenRowsTable,
      HiddenRow,
      $$HiddenRowsTableFilterComposer,
      $$HiddenRowsTableOrderingComposer,
      $$HiddenRowsTableAnnotationComposer,
      $$HiddenRowsTableCreateCompanionBuilder,
      $$HiddenRowsTableUpdateCompanionBuilder,
      (HiddenRow, BaseReferences<_$AppDatabase, $HiddenRowsTable, HiddenRow>),
      HiddenRow,
      PrefetchHooks Function()
    >;
typedef $$ShownRowsTableCreateCompanionBuilder = ShownRowsCompanion Function({
  required String jobId,
  required String mode,
  required DateTime shownAt,
  Value<int> rowid,
});
typedef $$ShownRowsTableUpdateCompanionBuilder = ShownRowsCompanion Function({
  Value<String> jobId,
  Value<String> mode,
  Value<DateTime> shownAt,
  Value<int> rowid,
});

class $$ShownRowsTableFilterComposer
    extends Composer<_$AppDatabase, $ShownRowsTable> {
  $$ShownRowsTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get jobId => $composableBuilder(
    column: $table.jobId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get mode => $composableBuilder(
    column: $table.mode,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get shownAt => $composableBuilder(
    column: $table.shownAt,
    builder: (column) => ColumnFilters(column),
  );
}

class $$ShownRowsTableOrderingComposer
    extends Composer<_$AppDatabase, $ShownRowsTable> {
  $$ShownRowsTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get jobId => $composableBuilder(
    column: $table.jobId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get mode => $composableBuilder(
    column: $table.mode,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get shownAt => $composableBuilder(
    column: $table.shownAt,
    builder: (column) => ColumnOrderings(column),
  );
}

class $$ShownRowsTableAnnotationComposer
    extends Composer<_$AppDatabase, $ShownRowsTable> {
  $$ShownRowsTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get jobId =>
      $composableBuilder(column: $table.jobId, builder: (column) => column);

  GeneratedColumn<String> get mode =>
      $composableBuilder(column: $table.mode, builder: (column) => column);

  GeneratedColumn<DateTime> get shownAt =>
      $composableBuilder(column: $table.shownAt, builder: (column) => column);
}

class $$ShownRowsTableTableManager
    extends
        RootTableManager<
          _$AppDatabase,
          $ShownRowsTable,
          ShownRow,
          $$ShownRowsTableFilterComposer,
          $$ShownRowsTableOrderingComposer,
          $$ShownRowsTableAnnotationComposer,
          $$ShownRowsTableCreateCompanionBuilder,
          $$ShownRowsTableUpdateCompanionBuilder,
          (ShownRow, BaseReferences<_$AppDatabase, $ShownRowsTable, ShownRow>),
          ShownRow,
          PrefetchHooks Function()
        > {
  $$ShownRowsTableTableManager(_$AppDatabase db, $ShownRowsTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$ShownRowsTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$ShownRowsTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$ShownRowsTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<String> jobId = const Value.absent(),
                Value<String> mode = const Value.absent(),
                Value<DateTime> shownAt = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => ShownRowsCompanion(
                jobId: jobId,
                mode: mode,
                shownAt: shownAt,
                rowid: rowid,
              ),
          createCompanionCallback:
              ({
                required String jobId,
                required String mode,
                required DateTime shownAt,
                Value<int> rowid = const Value.absent(),
              }) => ShownRowsCompanion.insert(
                jobId: jobId,
                mode: mode,
                shownAt: shownAt,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$ShownRowsTable, ShownRow>(table),
                  BaseReferences<_$AppDatabase, $ShownRowsTable, ShownRow>(
                    db,
                    table,
                    e,
                  ),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$ShownRowsTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDatabase,
      $ShownRowsTable,
      ShownRow,
      $$ShownRowsTableFilterComposer,
      $$ShownRowsTableOrderingComposer,
      $$ShownRowsTableAnnotationComposer,
      $$ShownRowsTableCreateCompanionBuilder,
      $$ShownRowsTableUpdateCompanionBuilder,
      (ShownRow, BaseReferences<_$AppDatabase, $ShownRowsTable, ShownRow>),
      ShownRow,
      PrefetchHooks Function()
    >;
typedef $$HeldRowsTableCreateCompanionBuilder = HeldRowsCompanion Function({
  required String jobId,
  required String title,
  required String mode,
  required DateTime heldAt,
  Value<int> rowid,
});
typedef $$HeldRowsTableUpdateCompanionBuilder = HeldRowsCompanion Function({
  Value<String> jobId,
  Value<String> title,
  Value<String> mode,
  Value<DateTime> heldAt,
  Value<int> rowid,
});

class $$HeldRowsTableFilterComposer
    extends Composer<_$AppDatabase, $HeldRowsTable> {
  $$HeldRowsTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get jobId => $composableBuilder(
    column: $table.jobId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get title => $composableBuilder(
    column: $table.title,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get mode => $composableBuilder(
    column: $table.mode,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get heldAt => $composableBuilder(
    column: $table.heldAt,
    builder: (column) => ColumnFilters(column),
  );
}

class $$HeldRowsTableOrderingComposer
    extends Composer<_$AppDatabase, $HeldRowsTable> {
  $$HeldRowsTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get jobId => $composableBuilder(
    column: $table.jobId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get title => $composableBuilder(
    column: $table.title,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get mode => $composableBuilder(
    column: $table.mode,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get heldAt => $composableBuilder(
    column: $table.heldAt,
    builder: (column) => ColumnOrderings(column),
  );
}

class $$HeldRowsTableAnnotationComposer
    extends Composer<_$AppDatabase, $HeldRowsTable> {
  $$HeldRowsTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get jobId =>
      $composableBuilder(column: $table.jobId, builder: (column) => column);

  GeneratedColumn<String> get title =>
      $composableBuilder(column: $table.title, builder: (column) => column);

  GeneratedColumn<String> get mode =>
      $composableBuilder(column: $table.mode, builder: (column) => column);

  GeneratedColumn<DateTime> get heldAt =>
      $composableBuilder(column: $table.heldAt, builder: (column) => column);
}

class $$HeldRowsTableTableManager
    extends
        RootTableManager<
          _$AppDatabase,
          $HeldRowsTable,
          HeldRow,
          $$HeldRowsTableFilterComposer,
          $$HeldRowsTableOrderingComposer,
          $$HeldRowsTableAnnotationComposer,
          $$HeldRowsTableCreateCompanionBuilder,
          $$HeldRowsTableUpdateCompanionBuilder,
          (HeldRow, BaseReferences<_$AppDatabase, $HeldRowsTable, HeldRow>),
          HeldRow,
          PrefetchHooks Function()
        > {
  $$HeldRowsTableTableManager(_$AppDatabase db, $HeldRowsTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$HeldRowsTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$HeldRowsTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$HeldRowsTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<String> jobId = const Value.absent(),
                Value<String> title = const Value.absent(),
                Value<String> mode = const Value.absent(),
                Value<DateTime> heldAt = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => HeldRowsCompanion(
                jobId: jobId,
                title: title,
                mode: mode,
                heldAt: heldAt,
                rowid: rowid,
              ),
          createCompanionCallback:
              ({
                required String jobId,
                required String title,
                required String mode,
                required DateTime heldAt,
                Value<int> rowid = const Value.absent(),
              }) => HeldRowsCompanion.insert(
                jobId: jobId,
                title: title,
                mode: mode,
                heldAt: heldAt,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$HeldRowsTable, HeldRow>(table),
                  BaseReferences<_$AppDatabase, $HeldRowsTable, HeldRow>(
                    db,
                    table,
                    e,
                  ),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$HeldRowsTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDatabase,
      $HeldRowsTable,
      HeldRow,
      $$HeldRowsTableFilterComposer,
      $$HeldRowsTableOrderingComposer,
      $$HeldRowsTableAnnotationComposer,
      $$HeldRowsTableCreateCompanionBuilder,
      $$HeldRowsTableUpdateCompanionBuilder,
      (HeldRow, BaseReferences<_$AppDatabase, $HeldRowsTable, HeldRow>),
      HeldRow,
      PrefetchHooks Function()
    >;
typedef $$KeyValueRowsTableCreateCompanionBuilder =
    KeyValueRowsCompanion Function({
      required String key,
      required String value,
      Value<int> rowid,
    });
typedef $$KeyValueRowsTableUpdateCompanionBuilder =
    KeyValueRowsCompanion Function({
      Value<String> key,
      Value<String> value,
      Value<int> rowid,
    });

class $$KeyValueRowsTableFilterComposer
    extends Composer<_$AppDatabase, $KeyValueRowsTable> {
  $$KeyValueRowsTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get key => $composableBuilder(
    column: $table.key,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get value => $composableBuilder(
    column: $table.value,
    builder: (column) => ColumnFilters(column),
  );
}

class $$KeyValueRowsTableOrderingComposer
    extends Composer<_$AppDatabase, $KeyValueRowsTable> {
  $$KeyValueRowsTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get key => $composableBuilder(
    column: $table.key,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get value => $composableBuilder(
    column: $table.value,
    builder: (column) => ColumnOrderings(column),
  );
}

class $$KeyValueRowsTableAnnotationComposer
    extends Composer<_$AppDatabase, $KeyValueRowsTable> {
  $$KeyValueRowsTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get key =>
      $composableBuilder(column: $table.key, builder: (column) => column);

  GeneratedColumn<String> get value =>
      $composableBuilder(column: $table.value, builder: (column) => column);
}

class $$KeyValueRowsTableTableManager
    extends
        RootTableManager<
          _$AppDatabase,
          $KeyValueRowsTable,
          KeyValueRow,
          $$KeyValueRowsTableFilterComposer,
          $$KeyValueRowsTableOrderingComposer,
          $$KeyValueRowsTableAnnotationComposer,
          $$KeyValueRowsTableCreateCompanionBuilder,
          $$KeyValueRowsTableUpdateCompanionBuilder,
          (
            KeyValueRow,
            BaseReferences<_$AppDatabase, $KeyValueRowsTable, KeyValueRow>,
          ),
          KeyValueRow,
          PrefetchHooks Function()
        > {
  $$KeyValueRowsTableTableManager(_$AppDatabase db, $KeyValueRowsTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$KeyValueRowsTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$KeyValueRowsTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$KeyValueRowsTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback: ({
            Value<String> key = const Value.absent(),
            Value<String> value = const Value.absent(),
            Value<int> rowid = const Value.absent(),
          }) => KeyValueRowsCompanion(key: key, value: value, rowid: rowid),
          createCompanionCallback:
              ({
                required String key,
                required String value,
                Value<int> rowid = const Value.absent(),
              }) => KeyValueRowsCompanion.insert(
                key: key,
                value: value,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$KeyValueRowsTable, KeyValueRow>(table),
                  BaseReferences<
                    _$AppDatabase,
                    $KeyValueRowsTable,
                    KeyValueRow
                  >(db, table, e),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$KeyValueRowsTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDatabase,
      $KeyValueRowsTable,
      KeyValueRow,
      $$KeyValueRowsTableFilterComposer,
      $$KeyValueRowsTableOrderingComposer,
      $$KeyValueRowsTableAnnotationComposer,
      $$KeyValueRowsTableCreateCompanionBuilder,
      $$KeyValueRowsTableUpdateCompanionBuilder,
      (
        KeyValueRow,
        BaseReferences<_$AppDatabase, $KeyValueRowsTable, KeyValueRow>,
      ),
      KeyValueRow,
      PrefetchHooks Function()
    >;

class $AppDatabaseManager {
  final _$AppDatabase _db;
  $AppDatabaseManager(this._db);
  $$TrackedRowsTableTableManager get trackedRows =>
      $$TrackedRowsTableTableManager(_db, _db.trackedRows);
  $$HiddenRowsTableTableManager get hiddenRows =>
      $$HiddenRowsTableTableManager(_db, _db.hiddenRows);
  $$ShownRowsTableTableManager get shownRows =>
      $$ShownRowsTableTableManager(_db, _db.shownRows);
  $$HeldRowsTableTableManager get heldRows =>
      $$HeldRowsTableTableManager(_db, _db.heldRows);
  $$KeyValueRowsTableTableManager get keyValueRows =>
      $$KeyValueRowsTableTableManager(_db, _db.keyValueRows);
}

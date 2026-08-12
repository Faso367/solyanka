class AuditResult {
  final double score;
  final List<String> findings;
  final List<String> missing;

  AuditResult({
    required this.score,
    required this.findings,
    required this.missing,
  });

  factory AuditResult.empty() =>
      AuditResult(score: 0, findings: [], missing: []);

  factory AuditResult.fromJson(Map<String, dynamic> json) {
    return AuditResult(
      score: (json['score'] as num?)?.toDouble() ?? 0.0,
      findings: List<String>.from(json['findings'] ?? []),
      missing: List<String>.from(json['missing'] ?? []),
    );
  }
}

class TextAuditResult extends AuditResult {
  final double fleschIndex;
  final double gunningIndex;
  final double waterPercentage;
  final double spamPercentage;

  TextAuditResult({
    required super.score,
    required super.findings,
    required super.missing,
    required this.fleschIndex,
    required this.gunningIndex,
    required this.waterPercentage,
    required this.spamPercentage,
  });

  factory TextAuditResult.empty() => TextAuditResult(
    score: 0,
    findings: [],
    missing: [],
    fleschIndex: 0,
    gunningIndex: 0,
    waterPercentage: 0,
    spamPercentage: 0,
  );

  factory TextAuditResult.fromJson(Map<String, dynamic> json) {
    return TextAuditResult(
      score: (json['score'] as num?)?.toDouble() ?? 0.0,
      findings: List<String>.from(json['findings'] ?? []),
      missing: List<String>.from(json['missing'] ?? []),
      fleschIndex: (json['flesch_index'] as num?)?.toDouble() ?? 0.0,
      gunningIndex: (json['gunning_index'] as num?)?.toDouble() ?? 0.0,
      waterPercentage: (json['water_percentage'] as num?)?.toDouble() ?? 0.0,
      spamPercentage: (json['spam_percentage'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class GeoAuditReport {
  final AuditResult geo;
  final AuditResult seo;
  final TextAuditResult text;
  final DateTime timestamp;
  final String? errorMessage;

  GeoAuditReport({
    required this.geo,
    required this.seo,
    required this.text,
    required this.timestamp,
    this.errorMessage,
  });
}

class GeoAnalyzer {
  static GeoAuditReport analyze(String jsonLdString) {
    return GeoAuditReport(
      geo: AuditResult.empty(),
      seo: AuditResult.empty(),
      text: TextAuditResult.empty(),
      timestamp: DateTime.now(),
      errorMessage:
          "Для получения детального отчета (GEO/SEO/Текст) требуется AI анализ.",
    );
  }
}

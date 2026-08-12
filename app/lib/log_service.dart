import 'package:flutter/foundation.dart';

class LogEntry {
  final DateTime timestamp;
  final String message;
  final String level;

  LogEntry(this.message, {this.level = 'INFO'}) : timestamp = DateTime.now();
}

class LogService {
  static final LogService _instance = LogService._internal();
  factory LogService() => _instance;
  LogService._internal();

  final List<LogEntry> _logs = [];

  void log(String message, {String level = 'INFO'}) {
    final entry = LogEntry(message, level: level);
    _logs.insert(0, entry); // Newest first
    if (_logs.length > 500) _logs.removeLast();
    debugPrint('[$level] $message');
  }

  List<LogEntry> get logs => List.unmodifiable(_logs);

  void clear() => _logs.clear();
}

final logger = LogService();

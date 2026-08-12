import 'dart:convert';

import 'package:genkit/genkit.dart';
import 'package:genkit_openai/genkit_openai.dart';

import 'geo_analyzer.dart';
import 'log_service.dart';

class GenkitAuditService {
  final String apiKey;
  final String? customHost;
  final String? modelName;
  late final Genkit ai;

  GenkitAuditService(this.apiKey, {this.customHost, this.modelName}) {
    final effectiveModelName = modelName ?? 'gemini/gemini-3-flash-preview';
    logger.log('Initializing Deep AI Audit with model: $effectiveModelName');

    ai = Genkit(
      plugins: [
        openAI(
          apiKey: apiKey,
          baseUrl: customHost,
          models: [CustomModelDefinition(name: effectiveModelName)],
        ),
      ],
    );
  }

  Future<GeoAuditReport> performAiAudit(String pageContent) async {
    if (pageContent.length < 100) {
      return GeoAuditReport(
        geo: AuditResult.empty(),
        seo: AuditResult.empty(),
        text: TextAuditResult.empty(),
        timestamp: DateTime.now(),
        errorMessage: 'Данные страницы слишком малы для анализа',
      );
    }

    final effectiveModelName = modelName ?? 'gemini/gemini-3-flash-preview';
    logger.log(
      'Starting Deep Content Audit. Input size: ${pageContent.length}',
    );

    try {
      final response = await ai.generate(
        model: openAI.model(effectiveModelName),
        config: OpenAIChatOptions(temperature: 0.0, jsonMode: true),
        prompt:
            '''
Ты — экспертный лингвист и ИИ-аудитор. Проведи аудит веб-страницы по трем направлениям: GEO, SEO и качество Текста.

1. GEO АУДИТ: Оцени разметку Schema.org и полезность фактов для LLM.
2. SEO АУДИТ: Оцени мета-теги, заголовки и техническую оптимизацию.
3. АНАЛИЗ ТЕКСТА (UX/Copywriting):
- Рассчитай индекс удобочитаемости Флеша (адаптированный для русского языка).
- Рассчитай индекс туманности Ганнинга.
- Оцени процент "воды" (бесполезного контента) и "заспамленности" (перебор ключевых слов).
- Проверь описание товара на предмет смысловой нагрузки.

ОТВЕТЬ СТРОГО В JSON (на РУССКОМ языке):
{
  "geo": { "score": 0-100, "findings": [], "missing": [] },
  "seo": { "score": 0-100, "findings": [], "missing": [] },
  "text": { 
    "score": 0-100, 
    "flesch_index": <число>, 
    "gunning_index": <число>, 
    "water_percentage": <0-100>, 
    "spam_percentage": <0-100>,
    "findings": ["анализ стиля, простоты, убедительности"], 
    "missing": ["как улучшить читаемость"] 
  }
}

ДАННЫЕ СТРАНИЦЫ:
$pageContent
''',
      );

      final resultText = response.text;
      if (resultText == null || resultText.isEmpty) {
        return GeoAuditReport(
          geo: AuditResult.empty(),
          seo: AuditResult.empty(),
          text: TextAuditResult.empty(),
          timestamp: DateTime.now(),
          errorMessage: 'ИИ вернул пустой ответ',
        );
      }

      String cleanJson = resultText;
      if (resultText.contains('```json')) {
        cleanJson = resultText.split('```json')[1].split('```')[0].trim();
      } else if (resultText.contains('```')) {
        cleanJson = resultText.split('```')[1].split('```')[0].trim();
      }

      final Map<String, dynamic> data = jsonDecode(cleanJson);

      return GeoAuditReport(
        geo: AuditResult.fromJson(data['geo'] ?? {}),
        seo: AuditResult.fromJson(data['seo'] ?? {}),
        text: TextAuditResult.fromJson(data['text'] ?? {}),
        timestamp: DateTime.now(),
      );
    } catch (e) {
      logger.log('Deep Audit Error: $e', level: 'ERROR');
      return GeoAuditReport(
        geo: AuditResult.empty(),
        seo: AuditResult.empty(),
        text: TextAuditResult.empty(),
        timestamp: DateTime.now(),
        errorMessage: 'Ошибка анализа: $e',
      );
    }
  }
}

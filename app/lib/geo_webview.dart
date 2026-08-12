import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app_config.dart';
import 'genkit_service.dart';
import 'geo_analyzer.dart';
import 'log_service.dart';

class GeoWebView extends StatefulWidget {
  final String url;
  const GeoWebView({super.key, required this.url});

  @override
  State<GeoWebView> createState() => _GeoWebViewState();
}

class _GeoWebViewState extends State<GeoWebView> {
  InAppWebViewController? webViewController;
  GeoAuditReport? currentReport;
  bool isAnalyzing = false;
  bool isProductPage = false;
  double loadingProgress = 0;

  double panelWidth = 450.0;
  final double minPanelWidth = 350.0;
  final double maxPanelWidth = 900.0;

  List<Map<String, String>> bookmarks = [];
  String? currentTitle;
  WebUri? lastUrl;
  String? apiKey;
  String? customHost;
  String? modelName;

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    final prefs = await SharedPreferences.getInstance();
    final key = await AppConfig.getApiKey();
    final host = await AppConfig.getCustomHost();
    final model = await AppConfig.getModelName();
    setState(() {
      apiKey = key;
      customHost = host;
      modelName = model;
      final String? bookmarksJson = prefs.getString('geo_bookmarks');
      if (bookmarksJson != null) {
        final List<dynamic> decoded = jsonDecode(bookmarksJson);
        bookmarks = decoded.map((e) => Map<String, String>.from(e)).toList();
      }
    });
  }

  Future<void> _saveBookmarks() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('geo_bookmarks', jsonEncode(bookmarks));
  }

  Future<void> _saveSettings(String key, String host, String model) async {
    await AppConfig.saveSettings(key, host, model);
    setState(() {
      apiKey = key;
      customHost = host;
      modelName = model;
    });
    logger.log('Настройки обновлены: $model');
  }

  bool _isBookmarked(String url) {
    return bookmarks.any((b) => b['url'] == url);
  }

  void _toggleBookmark() {
    if (lastUrl == null) return;
    final urlStr = lastUrl.toString();

    setState(() {
      if (_isBookmarked(urlStr)) {
        bookmarks.removeWhere((b) => b['url'] == urlStr);
        logger.log('Закладка удалена: $urlStr');
      } else {
        bookmarks.add({
          'name': currentTitle ?? 'Страница товара',
          'url': urlStr,
          'date': DateTime.now().toIso8601String(),
        });
        logger.log('Закладка добавлена: $urlStr');
      }
    });
    _saveBookmarks();
  }

  Future<void> _runAnalysis() async {
    if (webViewController == null || isAnalyzing) return;

    setState(() {
      isAnalyzing = true;
      currentReport = null;
    });

    logger.log(
      'Начинаю глубокий контент-аудит (GEO/SEO/Текст)... Ожидание 3.5с',
    );
    await Future.delayed(const Duration(milliseconds: 3500));

    if (!mounted) return;

    String jsCode = """
      (function() {
        try {
          var scripts = document.querySelectorAll('script[type="application/ld+json"]');
          var jsonLd = [];
          var hasProduct = false;
          
          for (var i = 0; i < scripts.length; i++) {
            try {
              var parsed = JSON.parse(scripts[i].innerText);
              var items = Array.isArray(parsed) ? parsed : [parsed];
              items.forEach(function(item) {
                jsonLd.push(item);
                if (item['@type'] === 'Product') hasProduct = true;
              });
            } catch (e) {}
          }
          
          if (!hasProduct && scripts.length > 0) return "RETRY_LATER";

          var description = "";
          var descEl = document.querySelector('[itemprop="description"]') || 
                         document.querySelector('.product-description') ||
                         document.querySelector('#description') ||
                         document.querySelector('.b-product-description');
          if (descEl) description = descEl.innerText;

          var data = {
            title: document.title,
            description: description,
            meta: Array.from(document.querySelectorAll('meta')).map(m => ({
              name: m.getAttribute('name') || m.getAttribute('property'),
              content: m.getAttribute('content')
            })).filter(m => m.name && m.content),
            headers: Array.from(document.querySelectorAll('h1, h2, h3')).map(h => ({
              tag: h.tagName,
              text: h.innerText
            })),
            jsonLd: jsonLd
          };
          
          return JSON.stringify(data);
        } catch (err) {
          return "ERROR: " + err.message;
        }
      })()
    """;

    try {
      var result = await webViewController!.evaluateJavascript(source: jsCode);
      if (result == "RETRY_LATER") {
        logger.log('Данные товара не найдены, повтор через 2с');
        await Future.delayed(const Duration(milliseconds: 2000));
        result = await webViewController!.evaluateJavascript(source: jsCode);
      }

      if (result != null) {
        String pageData = result.toString();
        if (pageData.startsWith('"') &&
            pageData.endsWith('"') &&
            pageData.length > 2) {
          pageData = jsonDecode(pageData);
        }

        final GeoAuditReport report;
        final effectiveApiKey = apiKey ?? await AppConfig.getApiKey();
        if (effectiveApiKey != null && effectiveApiKey.isNotEmpty) {
          final service = GenkitAuditService(
            effectiveApiKey,
            customHost: customHost ?? await AppConfig.getCustomHost(),
            modelName: modelName ?? await AppConfig.getModelName(),
          );
          report = await service.performAiAudit(pageData);
        } else {
          report = GeoAuditReport(
            geo: AuditResult.empty(),
            seo: AuditResult.empty(),
            text: TextAuditResult.empty(),
            timestamp: DateTime.now(),
            errorMessage: 'Введите API ключ в настройках.',
          );
        }

        if (mounted) {
          setState(() {
            currentReport = report;
            isAnalyzing = false;
          });
        }
      }
    } catch (e) {
      logger.log('Ошибка анализа: $e', level: 'ERROR');
      if (mounted) setState(() => isAnalyzing = false);
    }
  }

  void _checkUrl(WebUri? url) async {
    if (url == null) return;
    lastUrl = url;
    final isProduct = url.toString().contains('/product/');
    setState(() => isProductPage = isProduct);
    if (isProduct && !isAnalyzing) _runAnalysis();
  }

  void _showSettingsDialog() {
    final keyController = TextEditingController(text: apiKey);
    final hostController = TextEditingController(
      text: customHost ?? "https://generativelanguage.googleapis.com/",
    );
    final modelController = TextEditingController(
      text: modelName ?? "gemini-1.5-flash",
    );

    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text("Настройки ИИ"),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: keyController,
              decoration: const InputDecoration(labelText: "API Ключ"),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: hostController,
              decoration: const InputDecoration(labelText: "Кастомный хост"),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: modelController,
              decoration: const InputDecoration(labelText: "Имя модели"),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text("Отмена"),
          ),
          ElevatedButton(
            onPressed: () {
              _saveSettings(
                keyController.text,
                hostController.text,
                modelController.text,
              );
              Navigator.pop(context);
            },
            child: const Text("Сохранить"),
          ),
        ],
      ),
    );
  }

  void _showLogs() {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) => StatefulBuilder(
        builder: (context, setModalState) => DraggableScrollableSheet(
          initialChildSize: 0.8,
          maxChildSize: 0.95,
          expand: false,
          builder: (context, scrollController) => Container(
            padding: const EdgeInsets.all(16),
            child: Column(
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text(
                      "Системный лог",
                      style: TextStyle(
                        fontSize: 20,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    Row(
                      children: [
                        IconButton(
                          icon: const Icon(Icons.copy_all),
                          onPressed: () {
                            final allLogs = logger.logs
                                .map((l) => "[${l.level}] ${l.message}")
                                .join('\n');
                            Clipboard.setData(ClipboardData(text: allLogs));
                            ScaffoldMessenger.of(context).showSnackBar(
                              const SnackBar(content: Text("Скопировано")),
                            );
                          },
                        ),
                        IconButton(
                          icon: const Icon(Icons.refresh),
                          onPressed: () => setModalState(() {}),
                        ),
                        IconButton(
                          icon: const Icon(Icons.delete_sweep),
                          onPressed: () {
                            logger.clear();
                            setModalState(() {});
                          },
                        ),
                      ],
                    ),
                  ],
                ),
                const Divider(),
                Expanded(
                  child: ListView.builder(
                    controller: scrollController,
                    itemCount: logger.logs.length,
                    itemBuilder: (context, index) {
                      final log = logger.logs[index];
                      return Text(
                        "[${log.timestamp.minute}:${log.timestamp.second}] ${log.message}",
                        style: TextStyle(
                          fontSize: 11,
                          color: log.level == 'ERROR'
                              ? Colors.red
                              : Colors.black87,
                        ),
                      );
                    },
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  void _showBookmarks() {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) => StatefulBuilder(
        builder: (context, setModalState) => Container(
          height: MediaQuery.of(context).size.height * 0.7,
          padding: const EdgeInsets.all(16),
          child: Column(
            children: [
              const Text(
                "Ваши закладки",
                style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
              ),
              const Divider(),
              Expanded(
                child: bookmarks.isEmpty
                    ? const Center(child: Text("Закладок пока нет"))
                    : ListView.builder(
                        itemCount: bookmarks.length,
                        itemBuilder: (context, index) {
                          final b = bookmarks[index];
                          return ListTile(
                            title: Text(
                              b['name']!,
                              overflow: TextOverflow.ellipsis,
                            ),
                            subtitle: Text(b['url']!, maxLines: 1),
                            trailing: IconButton(
                              icon: const Icon(Icons.delete, color: Colors.red),
                              onPressed: () {
                                setState(() => bookmarks.removeAt(index));
                                setModalState(() {});
                                _saveBookmarks();
                              },
                            ),
                            onTap: () {
                              Navigator.pop(context);
                              webViewController?.loadUrl(
                                urlRequest: URLRequest(url: WebUri(b['url']!)),
                              );
                            },
                          );
                        },
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final bool bookmarked =
        lastUrl != null && _isBookmarked(lastUrl.toString());

    return Scaffold(
      appBar: AppBar(
        title: Text(isProductPage ? "Анализ товара" : "GEO AI Аудитор"),
        backgroundColor: Colors.blue[50],
        actions: [
          IconButton(icon: const Icon(Icons.terminal), onPressed: _showLogs),
          IconButton(
            icon: Icon(
              Icons.settings,
              color: (apiKey != null && apiKey!.isNotEmpty)
                  ? Colors.blue
                  : null,
            ),
            onPressed: _showSettingsDialog,
          ),
          if (isProductPage)
            IconButton(
              icon: Icon(
                bookmarked ? Icons.bookmark : Icons.bookmark_border,
                color: bookmarked ? Colors.blue : null,
              ),
              onPressed: _toggleBookmark,
            ),
          IconButton(
            icon: const Icon(Icons.list_alt),
            onPressed: _showBookmarks,
          ),
        ],
      ),
      body: LayoutBuilder(
        builder: (context, constraints) => Row(
          children: [
            Expanded(
              child: Stack(
                children: [
                  InAppWebView(
                    initialUrlRequest: URLRequest(url: WebUri(widget.url)),
                    onWebViewCreated: (controller) =>
                        webViewController = controller,
                    onLoadStart: (controller, url) =>
                        setState(() => loadingProgress = 0.01),
                    onLoadStop: (controller, url) {
                      setState(() => loadingProgress = 1.0);
                      _checkUrl(url);
                    },
                    onProgressChanged: (controller, progress) =>
                        setState(() => loadingProgress = progress / 100),
                    onUpdateVisitedHistory: (controller, url, isReload) =>
                        _checkUrl(url),
                  ),
                  if (loadingProgress > 0 && loadingProgress < 1.0)
                    Container(
                      color: Colors.white,
                      child: const Center(child: CircularProgressIndicator()),
                    ),
                ],
              ),
            ),
            if (isProductPage && loadingProgress >= 1.0) ...[
              GestureDetector(
                behavior: HitTestBehavior.translucent,
                onHorizontalDragUpdate: (details) {
                  setState(
                    () => panelWidth = (panelWidth - details.delta.dx).clamp(
                      minPanelWidth,
                      maxPanelWidth,
                    ),
                  );
                },
                child: Container(
                  width: 8,
                  color: Colors.grey[200],
                  child: Center(
                    child: Container(
                      width: 2,
                      height: 50,
                      color: Colors.grey[400],
                    ),
                  ),
                ),
              ),
              Container(
                width: (panelWidth < constraints.maxWidth - 50)
                    ? panelWidth
                    : constraints.maxWidth - 50,
                decoration: const BoxDecoration(
                  color: Colors.white,
                  boxShadow: [
                    BoxShadow(
                      color: Colors.black12,
                      blurRadius: 5,
                      offset: Offset(-2, 0),
                    ),
                  ],
                ),
                child: _buildAnalysisPanel(),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildAnalysisPanel() {
    if (isAnalyzing) {
      return const Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            CircularProgressIndicator(),
            SizedBox(height: 16),
            Text("ИИ проводит глубокий аудит..."),
          ],
        ),
      );
    }

    if (currentReport == null)
      return const Center(child: Text("Ожидание данных..."));

    if (currentReport!.errorMessage != null) {
      return Padding(
        padding: const EdgeInsets.all(20.0),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline, color: Colors.red, size: 60),
            const SizedBox(height: 16),
            const Text(
              "Ошибка анализа",
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 8),
            const Text(
              "Произошла ошибка. Детали в логах.",
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.red),
            ),
            const SizedBox(height: 24),
            ElevatedButton.icon(
              onPressed: _runAnalysis,
              icon: const Icon(Icons.refresh),
              label: const Text("Попробовать снова"),
            ),
          ],
        ),
      );
    }

    return DefaultTabController(
      length: 3,
      child: Column(
        children: [
          const TabBar(
            tabs: [
              Tab(text: "GEO"),
              Tab(text: "SEO"),
              Tab(text: "Текст"),
            ],
            labelColor: Colors.blueAccent,
            unselectedLabelColor: Colors.grey,
            labelPadding: EdgeInsets.zero,
          ),
          Expanded(
            child: TabBarView(
              children: [
                _buildAuditContent(currentReport!.geo, "GEO"),
                _buildAuditContent(currentReport!.seo, "SEO"),
                _buildTextAuditContent(currentReport!.text),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(16.0),
            child: ElevatedButton(
              onPressed: _runAnalysis,
              child: const Text("Перепроверить всё"),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildAuditContent(AuditResult result, String type) {
    return ListView(
      padding: const EdgeInsets.all(20.0),
      children: [
        Text(
          "$type Балл",
          style: TextStyle(fontSize: 16, color: Colors.grey[700]),
        ),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Flexible(
              child: Text(
                "${result.score.toInt()}%",
                style: const TextStyle(
                  fontSize: 48,
                  fontWeight: FontWeight.bold,
                  color: Colors.blueAccent,
                ),
              ),
            ),
            Icon(
              result.score > 70 ? Icons.check_circle : Icons.warning,
              color: result.score > 70 ? Colors.green : Colors.orange,
              size: 40,
            ),
          ],
        ),
        const Divider(),
        const Text("АНАЛИЗ:", style: TextStyle(fontWeight: FontWeight.bold)),
        ...result.findings.map(
          (f) => Padding(
            padding: const EdgeInsets.symmetric(vertical: 4),
            child: Text("✅ $f", style: const TextStyle(fontSize: 13)),
          ),
        ),
        if (result.missing.isNotEmpty) ...[
          const SizedBox(height: 16),
          const Text(
            "ЧТО ДОБАВИТЬ:",
            style: TextStyle(
              fontWeight: FontWeight.bold,
              color: Colors.redAccent,
            ),
          ),
          ...result.missing.map(
            (m) => Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Text(
                "❌ $m",
                style: const TextStyle(fontSize: 13, color: Colors.black87),
              ),
            ),
          ),
        ],
      ],
    );
  }

  Widget _buildTextAuditContent(TextAuditResult result) {
    return ListView(
      padding: const EdgeInsets.all(20.0),
      children: [
        Text(
          "Качество контента",
          style: TextStyle(fontSize: 16, color: Colors.grey[700]),
        ),
        Text(
          "${result.score.toInt()}%",
          style: const TextStyle(
            fontSize: 48,
            fontWeight: FontWeight.bold,
            color: Colors.blueAccent,
          ),
        ),
        const SizedBox(height: 16),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            _metricBox("Флеш", result.fleschIndex.toStringAsFixed(1)),
            _metricBox("Ганнинг", result.gunningIndex.toStringAsFixed(1)),
          ],
        ),
        const SizedBox(height: 10),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            _metricBox("Вода", "${result.waterPercentage.toInt()}%"),
            _metricBox("Спам", "${result.spamPercentage.toInt()}%"),
          ],
        ),
        const Divider(height: 32),
        const Text(
          "АНАЛИЗ ТЕКСТА:",
          style: TextStyle(fontWeight: FontWeight.bold),
        ),
        ...result.findings.map(
          (f) => Padding(
            padding: const EdgeInsets.symmetric(vertical: 4),
            child: Text("📝 $f", style: const TextStyle(fontSize: 13)),
          ),
        ),
        if (result.missing.isNotEmpty) ...[
          const SizedBox(height: 16),
          const Text(
            "РЕКОМЕНДАЦИИ:",
            style: TextStyle(fontWeight: FontWeight.bold, color: Colors.orange),
          ),
          ...result.missing.map(
            (m) => Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Text("💡 $m", style: const TextStyle(fontSize: 13)),
            ),
          ),
        ],
      ],
    );
  }

  Widget _metricBox(String label, String value) {
    return Container(
      width: 100,
      padding: const EdgeInsets.all(8),
      decoration: BoxDecoration(
        color: Colors.blueGrey[50],
        borderRadius: BorderRadius.circular(8),
      ),
      child: Column(
        children: [
          Text(label, style: const TextStyle(fontSize: 10, color: Colors.grey)),
          Text(
            value,
            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
          ),
        ],
      ),
    );
  }
}

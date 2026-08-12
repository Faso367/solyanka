import 'dart:convert';

import 'package:flutter/material.dart';

import 'app_config.dart';
import 'data.dart';
import 'db_service.dart';
import 'genkit_service.dart';
import 'geo_analyzer.dart';
import 'models.dart';

const Color kAccent = Color(0xFFC8102E);
const Color kAccent2 = Color(0xFF0B6B3A);
const Color kBg = Color(0xFFF6F7F9);
const Color kLine = Color(0xFFE5E7EB);
const Color kMuted = Color(0xFF6B7280);

class CatalogScreen extends StatelessWidget {
  const CatalogScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kBg,
      appBar: AppBar(
        title: const Text(
          'Строевик',
          style: TextStyle(fontWeight: FontWeight.w800, color: kAccent),
        ),
        backgroundColor: Colors.white,
        elevation: 0,
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(1),
          child: Container(color: kLine, height: 1),
        ),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(22),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Каталог строительных материалов',
              style: TextStyle(fontSize: 26, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 10),
            const Text(
              'Демонстрационный стенд для измерения и улучшения видимости стройматериалов в ответах генеративного поиска.',
              style: TextStyle(fontSize: 17),
            ),
            const SizedBox(height: 24),
            GridView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
                maxCrossAxisExtent: 300,
                childAspectRatio: 1.2,
                crossAxisSpacing: 14,
                mainAxisSpacing: 14,
              ),
              itemCount: CATEGORIES.length,
              itemBuilder: (context, index) {
                final cat = CATEGORIES[index];
                return _CategoryTile(category: cat);
              },
            ),
          ],
        ),
      ),
    );
  }
}

class _CategoryTile extends StatelessWidget {
  final Category category;
  const _CategoryTile({required this.category});

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: () => Navigator.push(
        context,
        MaterialPageRoute(
          builder: (context) => CategoryScreen(category: category),
        ),
      ),
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: kLine),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              category.name,
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 17),
            ),
            const SizedBox(height: 4),
            Text(
              'марка «${category.label}»',
              style: const TextStyle(color: kAccent2, fontSize: 13),
            ),
            const SizedBox(height: 6),
            Expanded(
              child: Text(
                category.blurb,
                style: const TextStyle(color: kMuted, fontSize: 14),
                maxLines: 3,
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class CategoryScreen extends StatelessWidget {
  final Category category;
  const CategoryScreen({super.key, required this.category});

  @override
  Widget build(BuildContext context) {
    final products = PRODUCTS.where((p) => p.category == category.key).toList();

    return Scaffold(
      backgroundColor: kBg,
      appBar: AppBar(
        title: Text(category.name),
        backgroundColor: Colors.white,
        elevation: 0,
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(22),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (category.hasCalculator) ...[
              ElevatedButton(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => const CalculatorScreen(),
                  ),
                ),
                style: ElevatedButton.styleFrom(
                  backgroundColor: kAccent,
                  foregroundColor: Colors.white,
                ),
                child: const Text('→ Калькулятор газоблока'),
              ),
              const SizedBox(height: 16),
            ],
            GridView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
                maxCrossAxisExtent: 260,
                childAspectRatio: 1.4,
                crossAxisSpacing: 14,
                mainAxisSpacing: 14,
              ),
              itemCount: products.length,
              itemBuilder: (context, index) {
                final prod = products[index];
                return _ProductCard(product: prod);
              },
            ),
          ],
        ),
      ),
    );
  }
}

class _ProductCard extends StatelessWidget {
  final Product product;
  const _ProductCard({required this.product});

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: () => Navigator.push(
        context,
        MaterialPageRoute(
          builder: (context) => ProductScreen(product: product),
        ),
      ),
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: kLine),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              product.name,
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 17),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 4),
            Text(
              product.thinDescription,
              style: const TextStyle(color: kMuted, fontSize: 14),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
          ],
        ),
      ),
    );
  }
}

class ProductScreen extends StatefulWidget {
  final Product product;
  const ProductScreen({super.key, required this.product});

  @override
  State<ProductScreen> createState() => _ProductScreenState();
}

class _ProductScreenState extends State<ProductScreen> {
  late Product product;
  GeoAuditReport? currentReport;
  bool isAnalyzing = false;
  double panelWidth = 450.0;
  String? apiKey;
  String? customHost;
  String? modelName;

  @override
  void initState() {
    super.initState();
    product = widget.product;
    _loadSettings();
    _loadLocalProduct();
  }

  Future<void> _loadLocalProduct() async {
    final local = await DatabaseService().getProduct(widget.product.id);
    if (local != null) {
      setState(() {
        product = local;
      });
    }
  }

  Future<void> _loadSettings() async {
    final key = await AppConfig.getApiKey();
    final host = await AppConfig.getCustomHost();
    final model = await AppConfig.getModelName();
    setState(() {
      apiKey = key;
      customHost = host;
      modelName = model;
    });
  }

  Future<void> _runAnalysis() async {
    if (isAnalyzing) return;

    setState(() {
      isAnalyzing = true;
      currentReport = null;
    });

    final effectiveApiKey = apiKey ?? await AppConfig.getApiKey();
    if (effectiveApiKey == null || effectiveApiKey.isEmpty) {
      setState(() {
        currentReport = GeoAuditReport(
          geo: AuditResult.empty(),
          seo: AuditResult.empty(),
          text: TextAuditResult.empty(),
          timestamp: DateTime.now(),
          errorMessage: 'Введите API ключ в настройках или через dart-define.',
        );
        isAnalyzing = false;
      });
      return;
    }

    try {
      final service = GenkitAuditService(
        effectiveApiKey,
        customHost: customHost ?? await AppConfig.getCustomHost(),
        modelName: modelName ?? await AppConfig.getModelName(),
      );
      final report = await service.performAiAudit(
        jsonEncode(product.toJson()),
      );
      if (mounted) {
        setState(() {
          currentReport = report;
          isAnalyzing = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          isAnalyzing = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kBg,
      appBar: AppBar(
        title: const Text('Анализ товара'),
        backgroundColor: Colors.white,
        actions: [
          IconButton(
            icon: const Icon(Icons.psychology, color: kAccent),
            onPressed: _runAnalysis,
            tooltip: 'Запустить ИИ аудит',
          ),
        ],
      ),
      body: LayoutBuilder(
        builder: (context, constraints) {
          return Row(
            children: [
              Expanded(child: _buildProductContent()),
              if (currentReport != null || isAnalyzing) ...[
                _buildResizer(),
                Container(
                  width: panelWidth.clamp(300.0, constraints.maxWidth - 100),
                  decoration: const BoxDecoration(
                    color: Colors.white,
                    boxShadow: [
                      BoxShadow(color: Colors.black12, blurRadius: 5),
                    ],
                  ),
                  child: _buildAnalysisPanel(),
                ),
              ],
            ],
          );
        },
      ),
    );
  }

  Widget _buildResizer() {
    return GestureDetector(
      onHorizontalDragUpdate: (details) {
        setState(() => panelWidth -= details.delta.dx);
      },
      child: Container(
        width: 8,
        color: kLine,
        child: Center(child: Container(width: 2, height: 40, color: kMuted)),
      ),
    );
  }

  Widget _buildProductContent() {
    final p = product;
    return LayoutBuilder(
      builder: (context, constraints) {
        bool isWide = constraints.maxWidth > 900;
        return SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildBreadcrumbs(),
              const SizedBox(height: 24),
              if (isWide)
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(flex: 1, child: _buildImageGallery(p)),
                    const SizedBox(width: 48),
                    Expanded(flex: 1, child: _buildProductInfo(p)),
                  ],
                )
              else
                Column(
                  children: [
                    _buildImageGallery(p),
                    const SizedBox(height: 32),
                    _buildProductInfo(p),
                  ],
                ),
              const SizedBox(height: 48),
              _buildProductDetails(p),
            ],
          ),
        );
      },
    );
  }

  Widget _buildBreadcrumbs() {
    return Text(
      'Главная  /  Строительные материалы  /  ${product.category}  /  ${product.name}',
      style: const TextStyle(color: kMuted, fontSize: 13),
    );
  }

  Widget _buildImageGallery(Product p) {
    final images =
        p.images ??
        [p.imageUrl ?? 'https://via.placeholder.com/600x600.png?text=No+Image'];
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Column(
          children: images
              .take(4)
              .map(
                (img) => Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Container(
                    width: 64,
                    height: 64,
                    decoration: BoxDecoration(
                      border: Border.all(color: kLine),
                      borderRadius: BorderRadius.circular(4),
                    ),
                    child: ClipRRect(
                      borderRadius: BorderRadius.circular(4),
                      child: Image.network(img, fit: BoxFit.cover),
                    ),
                  ),
                ),
              )
              .toList(),
        ),
        const SizedBox(width: 16),
        Expanded(
          child: Container(
            height: 500,
            decoration: BoxDecoration(
              border: Border.all(color: kLine),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Stack(
              children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(8),
                  child: Image.network(
                    images[0],
                    fit: BoxFit.contain,
                    width: double.infinity,
                    height: double.infinity,
                  ),
                ),
                Positioned(
                  top: 16,
                  right: 16,
                  child: Column(
                    children: [
                      _IconButton(icon: Icons.favorite_border),
                      const SizedBox(height: 12),
                      _IconButton(icon: Icons.bar_chart),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildProductInfo(Product p) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          p.h1,
          style: const TextStyle(fontSize: 32, fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 24),
        Text(
          '${p.price['value']} ₽',
          style: const TextStyle(fontSize: 36, fontWeight: FontWeight.w900),
        ),
        const SizedBox(height: 32),
        Row(
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              decoration: BoxDecoration(
                border: Border.all(color: kLine),
                borderRadius: BorderRadius.circular(8),
              ),
              child: const Text('шт', style: TextStyle(fontSize: 16)),
            ),
            const SizedBox(width: 16),
            Expanded(
              child: ElevatedButton(
                onPressed: () {},
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFFF9A825),
                  foregroundColor: Colors.black,
                  padding: const EdgeInsets.symmetric(vertical: 20),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(30),
                  ),
                  elevation: 0,
                ),
                child: const Text(
                  'в корзину',
                  style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 16),
        Row(
          children: [
            const Text('вернётся баллами ', style: TextStyle(color: kMuted)),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(
                color: const Color(0xFFFFF9C4),
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Text(
                '+12',
                style: TextStyle(
                  color: Color(0xFFF57F17),
                  fontWeight: FontWeight.bold,
                  fontSize: 12,
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 48),
        _buildIconInfo(
          Icons.home_outlined,
          'сегодня в Тюмени доступно: 40604 шт',
          isLink: true,
        ),
        const SizedBox(height: 12),
        _buildIconInfo(
          Icons.local_shipping_outlined,
          'доставим сегодня от 450 ₽',
        ),
      ],
    );
  }

  Widget _buildIconInfo(IconData icon, String text, {bool isLink = false}) {
    return Row(
      children: [
        Icon(icon, size: 20, color: kMuted),
        const SizedBox(width: 12),
        Expanded(
          child: Text(
            text,
            style: TextStyle(
              fontSize: 14,
              decoration: isLink ? TextDecoration.underline : null,
              color: isLink ? Colors.blue[800] : Colors.black87,
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildProductDetails(Product p) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'Описание и характеристики',
          style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 24),
        Text(p.richIntro, style: const TextStyle(fontSize: 16, height: 1.5)),
        const SizedBox(height: 32),
        const Text(
          'Характеристики',
          style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        const Divider(height: 32),
        Table(
          columnWidths: const {0: FlexColumnWidth(1), 1: FlexColumnWidth(2)},
          children: p.specs.entries.map((e) {
            return TableRow(
              children: [
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  child: Text(e.key, style: const TextStyle(color: kMuted)),
                ),
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  child: Text(e.value),
                ),
              ],
            );
          }).toList(),
        ),
        if (p.units.isNotEmpty) ...[
          const SizedBox(height: 32),
          const Text(
            'Единицы и расход',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
          ),
          const Divider(height: 32),
          _buildUnitsList(p.units),
        ],
      ],
    );
  }

  Widget _buildUnitsList(Map<String, dynamic> units) {
    final items = <String>[];
    if (units.containsKey('per_pallet_pieces') &&
        units.containsKey('per_pallet_m3')) {
      items.add(
        '1 поддон = ${units['per_pallet_pieces']} шт = ${units['per_pallet_m3']} м³',
      );
    }
    if (units.containsKey('pieces_per_m2_at_250')) {
      items.add(
        'на 1 м² кладки (250 мм) — ${units['pieces_per_m2_at_250']} шт',
      );
    }
    if (units.containsKey('consumption')) {
      items.add('расход — ${units['consumption']}');
    }
    return Column(
      children: items
          .map(
            (i) => Container(
              margin: const EdgeInsets.only(bottom: 6),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(6),
                border: Border.all(color: kLine),
              ),
              child: Row(
                children: [
                  const Text('↔ '),
                  Expanded(child: Text(i)),
                ],
              ),
            ),
          )
          .toList(),
    );
  }

  Widget _buildAnalysisPanel() {
    if (isAnalyzing) {
      return const Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            CircularProgressIndicator(color: kAccent),
            SizedBox(height: 16),
            Text("ИИ проводит глубокий аудит..."),
          ],
        ),
      );
    }
    return _AnalysisView(
      report: currentReport!,
      onRefresh: _runAnalysis,
      onImprove: _improveContent,
    );
  }

  Future<void> _improveContent() async {
    // This will be implemented in the next step to suggest improvements via AI
    // For now, let's just simulate a change to show the DB works
    final improved = product.copyWith(
      h1: '${product.h1} (Оптимизировано ИИ)',
    );

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Подтвердить изменения?'),
        content: Text('Новый заголовок: ${improved.h1}'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Отмена')),
          ElevatedButton(onPressed: () => Navigator.pop(context, true), child: const Text('Применить')),
        ],
      ),
    );

    if (confirmed == true) {
      await DatabaseService().saveProduct(improved);
      setState(() {
        product = improved;
      });
    }
  }
}

class _IconButton extends StatelessWidget {
  final IconData icon;
  const _IconButton({required this.icon});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(8),
      decoration: const BoxDecoration(
        color: Colors.white,
        shape: BoxShape.circle,
        boxShadow: [BoxShadow(color: Colors.black12, blurRadius: 4)],
      ),
      child: Icon(icon, size: 20, color: kMuted),
    );
  }
}

// Re-using bits from GeoWebView with slight styling adjustments
class _AnalysisView extends StatelessWidget {
  final GeoAuditReport report;
  final VoidCallback onRefresh;
  final VoidCallback onImprove;
  const _AnalysisView({
    required this.report,
    required this.onRefresh,
    required this.onImprove,
  });

  @override
  Widget build(BuildContext context) {
    if (report.errorMessage != null) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(
              report.errorMessage!,
              style: const TextStyle(color: Colors.red),
            ),
            const SizedBox(height: 16),
            ElevatedButton(onPressed: onRefresh, child: const Text('Повторить')),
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
            labelColor: kAccent,
            unselectedLabelColor: kMuted,
          ),
          Expanded(
            child: TabBarView(
              children: [
                _AuditSection(result: report.geo, type: "GEO"),
                _AuditSection(result: report.seo, type: "SEO"),
                _TextAuditSection(result: report.text),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(16.0),
            child: ElevatedButton.icon(
              onPressed: onImprove,
              icon: const Icon(Icons.auto_fix_high),
              label: const Text('Улучшить контент'),
              style: ElevatedButton.styleFrom(
                backgroundColor: kAccent2,
                foregroundColor: Colors.white,
                minimumSize: const Size.fromHeight(50),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _AuditSection extends StatelessWidget {
  final AuditResult result;
  final String type;
  const _AuditSection({required this.result, required this.type});

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Text("$type Балл", style: const TextStyle(color: kMuted)),
        Text(
          "${result.score.toInt()}%",
          style: const TextStyle(
            fontSize: 44,
            fontWeight: FontWeight.bold,
            color: kAccent,
          ),
        ),
        const Divider(),
        const Text("АНАЛИЗ:", style: TextStyle(fontWeight: FontWeight.bold)),
        ...result.findings.map(
          (f) => Text("✅ $f", style: const TextStyle(fontSize: 13)),
        ),
        if (result.missing.isNotEmpty) ...[
          const SizedBox(height: 16),
          const Text(
            "ЧТО ДОБАВИТЬ:",
            style: TextStyle(fontWeight: FontWeight.bold, color: Colors.red),
          ),
          ...result.missing.map(
            (m) => Text("❌ $m", style: const TextStyle(fontSize: 13)),
          ),
        ],
      ],
    );
  }
}

class _TextAuditSection extends StatelessWidget {
  final TextAuditResult result;
  const _TextAuditSection({required this.result});

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        const Text("Качество контента", style: TextStyle(color: kMuted)),
        Text(
          "${result.score.toInt()}%",
          style: const TextStyle(
            fontSize: 44,
            fontWeight: FontWeight.bold,
            color: kAccent,
          ),
        ),
        const SizedBox(height: 16),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceEvenly,
          children: [
            _MetricBox(
              label: "Флеш",
              value: result.fleschIndex.toStringAsFixed(1),
            ),
            _MetricBox(
              label: "Ганнинг",
              value: result.gunningIndex.toStringAsFixed(1),
            ),
          ],
        ),
        const Divider(),
        ...result.findings.map(
          (f) => Text("📝 $f", style: const TextStyle(fontSize: 13)),
        ),
      ],
    );
  }
}

class _MetricBox extends StatelessWidget {
  final String label;
  final String value;
  const _MetricBox({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(8),
      decoration: BoxDecoration(
        color: kBg,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Column(
        children: [
          Text(label, style: const TextStyle(fontSize: 10, color: kMuted)),
          Text(value, style: const TextStyle(fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }
}

class CalculatorScreen extends StatefulWidget {
  const CalculatorScreen({super.key});

  @override
  State<CalculatorScreen> createState() => _CalculatorScreenState();
}

class _CalculatorScreenState extends State<CalculatorScreen> {
  final pController = TextEditingController(text: '40');
  final hController = TextEditingController(text: '3');
  final tController = TextEditingController(text: '300');
  final oController = TextEditingController(text: '20');
  String result = '';

  void _calc() {
    double p = double.tryParse(pController.text) ?? 0;
    double h = double.tryParse(hController.text) ?? 0;
    double t = (double.tryParse(tController.text) ?? 0) / 1000;
    double o = double.tryParse(oController.text) ?? 0;

    double wall = (p * h - o).clamp(0.0, double.infinity);
    double vol = wall * t;
    double blockVol = 0.625 * 0.25 * t;
    int n = (vol / blockVol).ceil();
    int pallets = (n / 48).ceil();

    setState(() {
      result =
          'Объём кладки ${vol.toStringAsFixed(1)} м³ · $n блоков · ~$pallets поддонов';
    });
  }

  @override
  void initState() {
    super.initState();
    _calc();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kBg,
      appBar: AppBar(title: const Text('Калькулятор газоблока')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(22),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Расчёт количества газоблоков на дом',
              style: TextStyle(fontSize: 17),
            ),
            const SizedBox(height: 20),
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: kLine),
              ),
              child: Column(
                children: [
                  _Input(
                    label: 'Периметр дома, м',
                    controller: pController,
                    onChanged: _calc,
                  ),
                  _Input(
                    label: 'Высота стен, м',
                    controller: hController,
                    onChanged: _calc,
                  ),
                  _Input(
                    label: 'Толщина блока, мм',
                    controller: tController,
                    onChanged: _calc,
                  ),
                  _Input(
                    label: 'Проёмы, м²',
                    controller: oController,
                    onChanged: _calc,
                  ),
                  const SizedBox(height: 10),
                  Text(
                    result,
                    style: const TextStyle(
                      fontWeight: FontWeight.bold,
                      color: kAccent2,
                      fontSize: 16,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Input extends StatelessWidget {
  final String label;
  final TextEditingController controller;
  final VoidCallback onChanged;
  const _Input({
    required this.label,
    required this.controller,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label),
          SizedBox(
            width: 100,
            child: TextField(
              controller: controller,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(
                isDense: true,
                border: OutlineInputBorder(),
              ),
              onChanged: (_) => onChanged(),
            ),
          ),
        ],
      ),
    );
  }
}

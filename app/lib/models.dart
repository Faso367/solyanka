class Category {
  final String key;
  final String name;
  final String label;
  final String blurb;
  final bool hasCalculator;

  const Category({
    required this.key,
    required this.name,
    required this.label,
    required this.blurb,
    required this.hasCalculator,
  });

  factory Category.fromJson(Map<String, dynamic> json) {
    return Category(
      key: json['key'],
      name: json['name'],
      label: json['label'],
      blurb: json['blurb'],
      hasCalculator: json['has_calculator'] ?? false,
    );
  }
}

class Product {
  final String id;
  final String category;
  final String name;
  final String brand;
  final String title;
  final String h1;
  final String thinDescription;
  final String richIntro;
  final Map<String, String> specs;
  final List<String> standards;
  final Map<String, dynamic> units;
  final Map<String, dynamic> price;
  final List<String> use;
  final List<Map<String, String>> faq;
  final String? imageUrl;
  final List<String>? images;

  const Product({
    required this.id,
    required this.category,
    required this.name,
    required this.brand,
    required this.title,
    required this.h1,
    required this.thinDescription,
    required this.richIntro,
    required this.specs,
    required this.standards,
    required this.units,
    required this.price,
    required this.use,
    required this.faq,
    this.imageUrl,
    this.images,
  });

  factory Product.fromJson(Map<String, dynamic> json) {
    return Product(
      id: json['id'],
      category: json['category'],
      name: json['name'],
      brand: json['brand'],
      title: json['title'],
      h1: json['h1'],
      thinDescription: json['thin_description'],
      richIntro: json['rich_intro'],
      specs: Map<String, String>.from(json['specs']),
      standards: List<String>.from(json['standards']),
      units: Map<String, dynamic>.from(json['units']),
      price: Map<String, dynamic>.from(json['price']),
      use: List<String>.from(json['use']),
      faq: (json['faq'] as List)
          .map((e) => Map<String, String>.from(e))
          .toList(),
      imageUrl: json['image_url'],
      images: json['images'] != null ? List<String>.from(json['images']) : null,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'category': category,
      'name': name,
      'brand': brand,
      'title': title,
      'h1': h1,
      'thin_description': thinDescription,
      'rich_intro': richIntro,
      'specs': specs,
      'standards': standards,
      'units': units,
      'price': price,
      'use': use,
      'faq': faq,
      'image_url': imageUrl,
      'images': images,
    };
  }

  Product copyWith({
    String? id,
    String? category,
    String? name,
    String? brand,
    String? title,
    String? h1,
    String? thinDescription,
    String? richIntro,
    Map<String, String>? specs,
    List<String>? standards,
    Map<String, dynamic>? units,
    Map<String, dynamic>? price,
    List<String>? use,
    List<Map<String, String>>? faq,
    String? imageUrl,
    List<String>? images,
  }) {
    return Product(
      id: id ?? this.id,
      category: category ?? this.category,
      name: name ?? this.name,
      brand: brand ?? this.brand,
      title: title ?? this.title,
      h1: h1 ?? this.h1,
      thinDescription: thinDescription ?? this.thinDescription,
      richIntro: richIntro ?? this.richIntro,
      specs: specs ?? this.specs,
      standards: standards ?? this.standards,
      units: units ?? this.units,
      price: price ?? this.price,
      use: use ?? this.use,
      faq: faq ?? this.faq,
      imageUrl: imageUrl ?? this.imageUrl,
      images: images ?? this.images,
    );
  }
}

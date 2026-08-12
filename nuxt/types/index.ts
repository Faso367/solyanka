export interface Category {
  key: string;
  name: string;
  label: string;
  blurb: string;
  hasCalculator: boolean;
}

export interface Product {
  id: string;
  category: string;
  name: string;
  brand: string;
  title: string;
  h1: string;
  thin_description: string;
  rich_intro: string;
  specs: Record<string, string>;
  standards: string[];
  units: Record<string, any>;
  price: {
    value: number;
    unit: string;
    note?: string;
  };
  use: string[];
  faq: { q: string; a: string }[];
  image_url?: string;
  images?: string[];
}

export interface AuditResult {
  score: number;
  findings: string[];
  missing: string[];
}

export interface TextAuditResult extends AuditResult {
  flesch_index: number;
  gunning_index: number;
  water_percentage: number;
  spam_percentage: number;
}

export interface GeoAuditReport {
  geo: AuditResult;
  seo: AuditResult;
  text: TextAuditResult;
  timestamp: string;
  errorMessage?: string;
}

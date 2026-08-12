import { createRequire } from 'module';
const require = createRequire(import.meta.url);

export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig();
  const body = await readBody(event);

  // Динамически импортируем зависимости через require
  const { generate } = require('@genkit-ai/ai');

  let pageContent = body.content || '';

  if (body.url) {
    try {
      const html = await $fetch<string>(body.url);

      // Извлекаем JSON-LD
      const jsonLdMatches = html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g) || [];
      const jsonLdContent = jsonLdMatches.map(m => m.replace(/<[^>]*>?/gm, '')).join('\n');

      // Очищаем основной текст, но оставляем структуру заголовков
      const textContent = html
        .replace(/<script[\s\S]*?<\/script>/gi, '')
        .replace(/<style[\s\S]*?<\/style>/gi, '')
        .replace(/<[^>]*>?/gm, ' ')
        .substring(0, 10000);

      pageContent = `
--- ТЕХНИЧЕСКАЯ РАЗМЕТКА (JSON-LD) ---
${jsonLdContent}

--- ТЕКСТ СТРАНИЦЫ ---
${textContent}
`;
    } catch (e) {
      throw createError({
        statusCode: 400,
        statusMessage: `Failed to fetch URL: ${e}`
      });
    }
  }

  if (pageContent.length < 100) {
    throw createError({
      statusCode: 400,
      statusMessage: 'Данные страницы слишком малы для анализа'
    });
  }

  try {
    const response = await generate({
      model: 'googleai/gemini-1.5-flash-latest',
      prompt: `
Ты — экспертный лингвист и ИИ-аудитор. Проведи аудит веб-страницы по трем направлениям: GEO, SEO и качество Текста.
1. GEO АУДИТ: Оцени разметку Schema.org и полезность фактов для LLM.
2. SEO АУДИТ: Оцени мета-теги, заголовки и техническую оптимизацию.
3. АНАЛИЗ ТЕКСТА: Индексы читаемости, "вода", заспамленность.

ОТВЕТЬ СТРОГО В JSON (на РУССКОМ языке):
{
  "geo": { "score": 0-100, "findings": [], "missing": [] },
  "seo": { "score": 0-100, "findings": [], "missing": [] },
  "text": {
    "score": 0-100,
    "flesch_index": 0,
    "gunning_index": 0,
    "water_percentage": 0,
    "spam_percentage": 0,
    "findings": [],
    "missing": []
  }
}

ДАННЫЕ СТРАНИЦЫ:
${pageContent}
`,
      config: { temperature: 0 },
    });

    const resultText = response.text();
    let cleanJson = resultText;
    if (resultText.includes('```json')) {
      cleanJson = resultText.split('```json')[1].split('```')[0].trim();
    } else if (resultText.includes('```')) {
      cleanJson = resultText.split('```')[1].split('```')[0].trim();
    }

    const data = JSON.parse(cleanJson);
    return {
      ...data,
      timestamp: new Date().toISOString()
    };
  } catch (e) {
    console.error('Audit Error:', e);
    throw createError({
      statusCode: 500,
      statusMessage: `Ошибка анализа ИИ: ${e}`
    });
  }
});

import { createRequire } from 'module';
const require = createRequire(import.meta.url);

export default defineNitroPlugin((nitroApp) => {
  const config = useRuntimeConfig();

  if (config.geminiApiKey && config.geminiCustomHost) {
    const proxyUrl = config.geminiCustomHost.endsWith('/')
      ? config.geminiCustomHost.slice(0, -1)
      : config.geminiCustomHost;

    const { fetch: originalFetch } = global;

    // @ts-ignore
    global.fetch = async (url: string | URL, options: any) => {
      let urlStr = url.toString();

      if (urlStr.includes('generativelanguage.googleapis.com')) {
        // 1. Подменяем хост
        urlStr = urlStr.replace('https://generativelanguage.googleapis.com', proxyUrl);

        // 2. Подменяем модель на ТОЧНУЮ строку из ошибки прокси
        // Заменяем gemini-1.5-flash-latest на gemini/gemini-3-flash-preview
        if (urlStr.includes('gemini-1.5-flash-latest')) {
          urlStr = urlStr.replace('gemini-1.5-flash-latest', 'gemini/gemini-3-flash-preview');
        }

        console.log(`[Proxy] Redirecting to: ${urlStr}`);

        // 3. Если есть тело запроса, проверим нет ли там упоминания старой модели
        if (options?.body && typeof options.body === 'string') {
          if (options.body.includes('gemini-1.5-flash-latest')) {
             options.body = options.body.replace(/"gemini-1.5-flash-latest"/g, '"gemini/gemini-3-flash-preview"');
          }
        }

        if (options?.headers) {
          const apiKey = options.headers['x-goog-api-key'];
          if (apiKey && !options.headers['Authorization']) {
            options.headers['Authorization'] = `Bearer ${apiKey}`;
          }
        }

        return originalFetch(urlStr, options);
      }

      return originalFetch(url, options);
    };

    try {
      const { configureGenkit } = require('@genkit-ai/core');
      const { googleAI } = require('@genkit-ai/googleai');

      configureGenkit({
        plugins: [googleAI({ apiKey: config.geminiApiKey })],
        logLevel: 'debug',
      });

      console.log('Genkit Monkey-Patched: Exact model swap applied');
    } catch (e) {
      console.error('Failed to configure Genkit:', e);
    }
  }
});

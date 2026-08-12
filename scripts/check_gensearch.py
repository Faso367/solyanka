#!/usr/bin/env python3
"""Автономная проверка ключа Yandex GenSearch — без харнесса, только stdlib.

Запуск (любой из вариантов):
    python3 check_gensearch.py                      # берёт из .env или окружения
    python3 check_gensearch.py <API_KEY> <FOLDER_ID>
    YANDEX_API_KEY=... YANDEX_FOLDER_ID=... python3 check_gensearch.py

Делает один запрос к GenSearch и печатает понятный вердикт:
  - 200  → ключ работает, показывает ответ и источники;
  - 403 Permission denied → нет роли search-api.webSearch.user или узкий scope;
  - 401  → ключ невалиден/просрочен;
  - иначе → печатает тело ответа.
"""
import json
import os
import sys
import urllib.error
import urllib.request

URL = "https://searchapi.api.cloud.yandex.net/v2/gen/search"
TEST_QUERY = "что такое Строительный двор"


def load_env_file(path):
    """Прочитать KEY=VALUE из .env, не перетирая уже заданное окружение."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def get_creds():
    # 1) аргументы командной строки
    if len(sys.argv) >= 3:
        return sys.argv[1], sys.argv[2]
    # 2) окружение или .env (в текущей папке и на уровень выше)
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(here, "..", ".env"),
                 os.path.join(here, "..", "..", ".env"),
                 os.path.join(os.getcwd(), ".env")):
        load_env_file(cand)
    return os.environ.get("YANDEX_API_KEY", ""), os.environ.get("YANDEX_FOLDER_ID", "")


def mask(s):
    return (s[:6] + "…" + s[-4:]) if s and len(s) > 12 else ("(пусто)" if not s else s)


def extract_text_and_sources(raw):
    """Разобрать ответ (одиночный JSON или поток) → (текст, источники[])."""
    raw = (raw or "").strip()
    objs = []
    try:
        v = json.loads(raw)
        objs = v if isinstance(v, list) else [v]
    except json.JSONDecodeError:
        dec = json.JSONDecoder()
        i, n = 0, len(raw)
        while i < n:
            while i < n and raw[i] in " \r\n\t":
                i += 1
            if i >= n:
                break
            try:
                obj, end = dec.raw_decode(raw, i)
                objs.append(obj)
                i = end
            except json.JSONDecodeError:
                nl = raw.find("\n", i)
                if nl == -1:
                    break
                i = nl + 1
    text, sources, seen = "", [], set()
    for o in objs:
        node = o.get("result", o) if isinstance(o, dict) else {}
        if not isinstance(node, dict):
            continue
        msg = node.get("message") or {}
        content = (msg.get("content") if isinstance(msg, dict) else msg) or node.get("content") or ""
        if isinstance(content, list):
            content = " ".join(c.get("text", "") if isinstance(c, dict) else str(c) for c in content)
        if content and len(content) > len(text):
            text = content
        for s in (node.get("sources") or []):
            if isinstance(s, dict) and s.get("used") is not False:
                url = s.get("url") or s.get("link") or ""
                if url and url not in seen:
                    seen.add(url)
                    sources.append(url)
    return text, sources


def main():
    key, folder = get_creds()
    print("=== Проверка ключа GenSearch ===")
    print("YANDEX_API_KEY :", mask(key))
    print("YANDEX_FOLDER_ID:", mask(folder))
    if not key or not folder:
        print("\n❌ Не заданы ключ и/или folderId. Передай аргументами или через .env/окружение.")
        sys.exit(2)

    body = json.dumps({"messages": [{"content": TEST_QUERY, "role": "ROLE_USER"}],
                       "folderId": folder}).encode()
    req = urllib.request.Request(URL, data=body, headers={
        "Authorization": f"Api-Key {key}", "Content-Type": "application/json"})
    print(f"\nЗапрос: «{TEST_QUERY}» → {URL}")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", "replace")
            status = resp.status
    except urllib.error.HTTPError as e:
        status = e.code
        errbody = e.read().decode("utf-8", "replace")
        print(f"\n❌ HTTP {status}")
        print("Тело:", errbody[:600])
        if status == 403:
            print("\n→ Ключ валиден, но НЕТ ПРАВ на GenSearch. Проверь:")
            print("  1. scope ключа = «Без ограничений» (иначе пересоздай ключ);")
            print("  2. на сервисном аккаунте ключа выдана роль search-api.webSearch.user")
            print(f"     на каталоге {mask(folder)};")
            print("  3. Search API подключён к этому каталогу; платёжный аккаунт активен.")
        elif status == 401:
            print("\n→ Ключ невалиден или просрочен. Создай новый API-ключ и обнови .env.")
        sys.exit(1)
    except urllib.error.URLError as e:
        print(f"\n❌ Сеть/соединение: {e}")
        sys.exit(1)

    text, sources = extract_text_and_sources(raw)
    print(f"\n✅ HTTP {status}. Ответ получен, длина текста: {len(text)} симв.")
    if text:
        print("\n--- Ответ (первые 500 символов) ---")
        print(text[:500])
    print("\nИсточники (used):", sources[:10] or "нет")
    low = (text + " " + " ".join(sources)).lower()
    hit = any(w in low for w in ("строительн", "стройдвор", "sdvor"))
    print("\nКонтроль: Строительный двор в ответе —", "НАЙДЕН ✅" if hit else "не найден ⚠️")
    if not text:
        print("\n⚠️ Текст пустой при HTTP 200 — пришли этот вывод, поправлю разбор формата.")


if __name__ == "__main__":
    main()

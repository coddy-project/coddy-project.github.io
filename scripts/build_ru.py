"""Build the Russian static pages from the English page structure.

Run ``python scripts/build_ru.py`` after editing the English pages or the
translations. The generated files are committed so GitHub Pages needs no build;
``python -m unittest discover -s scripts`` checks that they are up to date.
"""

from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path

from ru_translations import TRANSLATIONS


ROOT = Path(__file__).resolve().parent.parent
PRESERVE = {
    line for line in Path(__file__).with_name("ru_preserve.txt").read_text(encoding="utf-8").splitlines()
    if line and not line.startswith("#")
}
PAGES = {
    "index.html": "ru/index.html",
    "compare/index.html": "ru/compare/index.html",
    "compare/2026-09-12/index.html": "ru/compare/2026-09-12/index.html",
}
RAW_TAGS = {"script", "style", "pre", "code", "svg"}
# Marks that close a phrase. A fragment starting with one sits right after the
# inline element before it, one starting with a word needs a space there.
CLOSING_PUNCTUATION = tuple(",.;:!?)")
ATTRIBUTE_TRANSLATIONS = {
    "Two cosmonauts in orange Soviet spacesuits studying the flight plan": "Два космонавта в оранжевых советских скафандрах изучают план полёта",
    "Coddy agent": "Coddy Agent",
    "Coddy console after a session goal is complete, the goal status in the footer": "Терминальная консоль Coddy после выполненной цели сессии, статус цели в футере",
    "Coddy web UI edits window with the patch of each changed file": "Окно правок веб-интерфейса Coddy с патчем каждого изменённого файла",
    "Zed with the Coddy thread showing the verdict of a session goal": "Zed с сессией Coddy, в которой показан вердикт цели сессии",
    "Termux on an Android phone next to the relay's web UI with the phone's workspace open in the Files window": "Termux на телефоне с Android рядом с веб-интерфейсом ретранслятора, в котором окно \"Файлы\" открывает рабочую папку телефона",
    "Comparison date": "Дата сравнения",
    "Breadcrumb": "Навигационная цепочка",
    "Capabilities": "Возможности",
    "Coddy agent home": "Главная страница Coddy",
    "Coddy desktop with two chats in separate tabs": "Окно Coddy с двумя чатами в отдельных вкладках",
    "Coddy desktop menu with window and startup settings": "Меню Coddy с настройками окна и автозапуска",
    "Coddy desktop chat in the light theme": "Чат в настольном приложении Coddy со светлой темой",
    "Coddy surfaces": "Интерфейсы Coddy",
    "Copy Homebrew install command": "Копировать команду установки Homebrew",
    "Copy compose file": "Копировать Compose-файл",
    "Copy deb install commands": "Копировать команды установки deb",
    "Copy docker command": "Копировать команду Docker",
    "Copy install command": "Копировать команду установки",
    "Copy rpm install commands": "Копировать команды установки rpm",
    "Docker install method": "Способ установки через Docker",
    "Install platform": "Платформа установки",
    "Language": "Язык",
    "Linux install method": "Способ установки в Linux",
    "Open menu": "Открыть меню",
    "Play demo: Coddy console TUI, 2:11": "Воспроизвести демо терминальной консоли Coddy, 2:11",
    "Play demo: Coddy on an Android phone in a swarm, 2:00": "Воспроизвести демо Coddy на телефоне с Android в рое узлов, 2:00",
    "Play demo: Coddy inside Zed over ACP, 2:17": "Воспроизвести демо Coddy в Zed через ACP, 2:17",
    "Play demo: Coddy web UI, 1:50": "Воспроизвести демо веб-интерфейса Coddy, 1:50",
    "Play demo: Coddy for Browser in Chrome, 1:38": "Воспроизвести демо Coddy for Browser в Chrome, 1:38",
    "Chrome with the Coddy web UI in the side panel asking whether Coddy may use a website": "Chrome с веб-интерфейсом Coddy в боковой панели, где расширение спрашивает, можно ли Coddy работать на сайте",
    "Site menu": "Меню сайта",
    "macOS install method": "Способ установки в macOS",
    "Latest release on GitHub": "Последний релиз на GitHub",
    "Sitemap": "Карта сайта",
}


def normalize(value: str) -> str:
    return " ".join(html.unescape(value).split())


class TranslateHTML(HTMLParser):
    def __init__(self, page: str):
        super().__init__(convert_charrefs=False)
        self.page = page
        self.parts: list[str] = []
        self.stack: list[str] = []
        self.untranslated: set[str] = set()
        self.used: set[str] = set()

    def handle_decl(self, decl: str) -> None:
        self.parts.append(f"<!{decl}>")

    def handle_comment(self, data: str) -> None:
        self.parts.append(f"<!--{data}-->")

    def localize_tag(self, tag: str, attrs: list[tuple[str, str | None]]) -> str:
        """The tag as written, with its language, readable attributes and asset paths localized.
        A self-closing tag such as <img ... /> takes the same path as an opening one."""
        raw = self.get_starttag_text()
        if tag == "html":
            raw = raw.replace('lang="en"', 'lang="ru"')
        for key, value in attrs:
            if key in {"aria-label", "alt", "title"} and value in ATTRIBUTE_TRANSLATIONS:
                translated = f'{key}="{html.escape(ATTRIBUTE_TRANSLATIONS[value], quote=True)}"'
                # The source may write an apostrophe as it is or as an entity.
                for written in (html.escape(value, quote=True), html.escape(value, quote=False).replace('"', "&quot;")):
                    raw = raw.replace(f'{key}="{written}"', translated)
        if self.page == "index.html":
            raw = re.sub(r'((?:href|src|data-video)=")(assets/|styles\.css)', r'\1/\2', raw)
        return raw

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.parts.append(self.localize_tag(tag, attrs))
        self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.parts.append(self.localize_tag(tag, attrs))

    def handle_endtag(self, tag: str) -> None:
        self.parts.append(f"</{tag}>")
        if tag in self.stack:
            self.stack = self.stack[: len(self.stack) - 1 - self.stack[::-1].index(tag)]

    def handle_data(self, data: str) -> None:
        if any(tag in RAW_TAGS for tag in self.stack):
            self.parts.append(data)
            return
        source = normalize(data)
        if not source:
            self.parts.append(data)
            return
        translated = TRANSLATIONS.get(source)
        if translated is None and source not in PRESERVE:
            self.untranslated.add(source)
            self.parts.append(data)
            return
        self.used.add(source)
        if translated is None:
            self.parts.append(data)
            return
        leading = re.match(r"\s*", data).group()
        trailing = re.search(r"\s*$", data).group()
        # Russian word order moves punctuation across an inline element such as
        # <code>, so the English spacing around the fragment does not always fit.
        if translated.startswith(CLOSING_PUNCTUATION):
            leading = ""
        elif not leading and source.startswith(CLOSING_PUNCTUATION):
            leading = " "
        self.parts.append(leading + html.escape(translated, quote=False) + trailing)

    def handle_entityref(self, name: str) -> None:
        self.parts.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.parts.append(f"&#{name};")

    def handle_pi(self, data: str) -> None:
        self.parts.append(f"<?{data}>")


def set_meta(page: str, *, title: str, description: str, url: str, social: dict[str, str]) -> str:
    replacements = {
        r"<title>.*?</title>": f"<title>{html.escape(title)}</title>",
        r'<meta name="description" content="[^"]*" />':
            f'<meta name="description" content="{html.escape(description, quote=True)}" />',
        r'<link rel="canonical" href="[^"]*" />':
            f'<link rel="canonical" href="{url}" />',
        r'<meta property="og:locale" content="[^"]*" />':
            '<meta property="og:locale" content="ru_RU" />',
        r'<meta property="og:locale:alternate" content="[^"]*" />':
            '<meta property="og:locale:alternate" content="en_US" />',
        r'<meta property="og:url" content="[^"]*" />':
            f'<meta property="og:url" content="{url}" />',
    }
    for key, value in social.items():
        for attribute, prefix in (("property", "og"), ("name", "twitter")):
            tag = f'<meta {attribute}="{prefix}:{key}" content="'
            replacements[tag + r'[^"]*" />'] = f'{tag}{html.escape(value, quote=True)}" />'
    for pattern, replacement in replacements.items():
        page, count = re.subn(pattern, lambda _: replacement, page, count=1, flags=re.S)
        if count != 1:
            raise ValueError(f"Could not replace {pattern}")
    return page


def localize(page: str, source: str) -> str:
    is_compare = source.startswith("compare/")
    en_path = "/" + source.removesuffix("index.html")
    ru_path = "/ru" + en_path
    title = (
        "Coddy и другие агентные харнесы - сравнение 2026 года"
        if is_compare else "Coddy Agent - универсальный агент в одном Go-бинарнике"
    )
    description = (
        "Сравнение Coddy с 19 другими агентными харнесами: поставка, интерфейсы, расширяемость, контекст и безопасность."
        if is_compare else
        "Coddy Agent - агентный харнес для distroless: один Go-бинарник с настольным приложением, терминальной консолью, ACP для редакторов, "
        "встроенным веб-интерфейсом, шлюзом Telegram, планировщиком cron, ретранслятором роя и удалённым управлением, "
        "а также правилами, навыками, субагентами, хуками, MCP и вашими ключами API."
    )
    if source == "compare/2026-09-12/index.html":
        title = "Coddy и другие агентные харнесы - сравнение за сентябрь 2026 года"
        social = {
            "title": "Coddy и 19 других агентных харнесов",
            "description": "В пяти таблицах сравниваем установку, интерфейсы, расширения, работу с контекстом и безопасность. Данные за сентябрь 2026 года.",
            "image": "https://coddy.dev/assets/og-compare-ru.jpg?v=2",
            "image:alt": "20 агентных харнесов, сентябрь 2026 года. Вокруг звезды Coddy вращаются 19 планет.",
        }
    elif is_compare:
        description = "Сравнение Coddy 1.4.80 и ещё 21 проекта на 12 декабря 2026 года. Выбор моделей, интерфейсы, расширения, память, планировщики и изоляция команд."
        social = {
            "title": "Coddy и ещё 21 агентный харнес",
            "description": "Сравните Coddy с одним проектом или посмотрите все 22 в пяти таблицах. Данные на 12 декабря 2026 года.",
            "image": "https://coddy.dev/assets/og-compare-2026-12-ru.jpg?v=1",
            "image:alt": "22 агентных харнеса, декабрь 2026 года. Вокруг звезды Coddy вращаются планеты.",
        }
    else:
        social = {
            "title": "Coddy - единый ИИ-агент. Где угодно.",
            "description": "Работайте в приложении, терминале, IDE, браузере или мессенджере. Запустите Coddy на своём сервере или объедините несколько машин в рой.",
            "image": "https://coddy.dev/assets/og-flight-ru.jpg?v=3",
            "image:alt": "Единый ИИ-агент. Где угодно. Ракета Coddy взлетает над планетой на рассвете.",
        }
    page = set_meta(page, title=title, description=description, url="https://coddy.dev" + ru_path, social=social)
    page = page.replace(f'href="{en_path}" lang="en" hreflang="en" aria-current="page"',
                        f'href="{en_path}" lang="en" hreflang="en"')
    page = page.replace(f'href="{ru_path}" lang="ru" hreflang="ru"',
                        f'href="{ru_path}" lang="ru" hreflang="ru" aria-current="page"')
    # Keep the English language switch on the same edition.
    page = re.sub(r'href="(/compare/(?:[0-9-]+/)?)"(?! lang="en")', r'href="/ru\1"', page)
    page = page.replace('href="/#', 'href="/ru/#')
    page = page.replace('href="/" lang="en"', 'href="@@EN_HOME@@" lang="en"')
    page = page.replace('href="/"', 'href="/ru/"')
    page = page.replace('href="@@EN_HOME@@"', 'href="/"')
    # The documentation is translated too: a page of it opens in Russian
    # (coddy.dev/ru/docs/<slug>, docs/ru/ on GitHub), the hub included.
    page = page.replace('https://coddy.dev/docs/', 'https://coddy.dev/ru/docs/')
    page = page.replace('https://github.com/coddy-project/coddy-agent/tree/main/docs"',
                        'https://github.com/coddy-project/coddy-agent/tree/main/docs/ru"')
    page = page.replace('btn.textContent = "Copied"', 'btn.textContent = "Скопировано"')
    page = page.replace('btn.textContent = "Copy"', 'btn.textContent = "Копировать"')
    # The English JSON-LD is replaced with a locale-accurate WebPage record.
    structured = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "@id": "https://coddy.dev" + ru_path + "#webpage",
        "url": "https://coddy.dev" + ru_path,
        "name": title,
        "description": description,
        "inLanguage": "ru",
        "image": social["image"],
        "isPartOf": {"@id": "https://coddy.dev/#website"},
    }
    page, count = re.subn(
        r'<script type="application/ld\+json">.*?</script>',
        '<script type="application/ld+json">\n  ' + json.dumps(structured, ensure_ascii=False, indent=2) + '\n  </script>',
        page, count=1, flags=re.S,
    )
    if count != 1:
        raise ValueError("Missing JSON-LD")
    return page


def build(source: str) -> tuple[str, set[str]]:
    """Return the Russian page for an English one and the entries of the
    translation table and of ru_preserve.txt that it used."""
    parser = TranslateHTML(source)
    parser.feed((ROOT / source).read_text(encoding="utf-8"))
    untranslated = sorted(parser.untranslated)
    if untranslated:
        raise ValueError(
            f"{source}: translate these text fragments or add deliberate names to ru_preserve.txt:\n"
            + "\n".join("  " + value for value in untranslated)
        )
    return localize("".join(parser.parts), source), parser.used


def main() -> None:
    for source, target in PAGES.items():
        result, _ = build(source)
        output = ROOT / target
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(result, encoding="utf-8")
        print(f"Built {target}")


if __name__ == "__main__":
    main()

"""Checks for the site pages. Run them from the repository root:

    python3 -m unittest discover -s scripts

They catch what is easy to miss in review: a Russian page that no longer
matches its English source, translations no page uses, a word the builder glued
to an inline element, typography the site copy avoids, and the sitemap and FAQ
copies of text that also lives on the pages.
"""

from __future__ import annotations

import html
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_ru  # noqa: E402
from ru_translations import TRANSLATIONS  # noqa: E402

ROOT = build_ru.ROOT
RUSSIAN_PAGES = tuple(build_ru.PAGES.values())
PRIVACY_PRODUCTS = ("mobile", "agent", "browser", "extensions")
PRIVACY_PAGES = ("privacy/index.html", *(f"privacy/{name}/index.html" for name in PRIVACY_PRODUCTS))
SITE_PAGES = (*build_ru.PAGES, *RUSSIAN_PAGES, *PRIVACY_PAGES)

# The site copy uses a hyphen in place of both dashes and straight quotes only.
FORBIDDEN_CHARACTERS = {
    "—": "long dash",
    "–": "en dash",
    "«": "guillemet",
    "»": "guillemet",
    "“": "curly quote",
    "”": "curly quote",
    "‘": "curly quote",
    "’": "curly quote",
}
FORBIDDEN_RUSSIAN_WORDS = {
    "агентск": "the adjective for agent is агентный",
}

INLINE = r"(?:code|a|strong|em|kbd)"
GLUED_TO_INLINE = re.compile(rf"</{INLINE}>(?=[^\W\d_])")
SPACE_BEFORE_PUNCTUATION = re.compile(rf"</{INLINE}>\s+(?=[,.;:!?)])")


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def around(text: str, index: int) -> str:
    return " ".join(text[max(0, index - 50):index + 50].split())


def page_title(path: str) -> str:
    return html.unescape(re.search(r"<title>(.*?)</title>", read(path), re.S).group(1))


def json_ld(path: str) -> list:
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', read(path), re.S)
    return [json.loads(block) for block in blocks]


class FaqParser(HTMLParser):
    """Collects the questions and answers of the landing page FAQ as plain text."""

    def __init__(self) -> None:
        super().__init__()
        self.answers: dict[str, str] = {}
        self.inside = False
        self.question = ""
        self.tag = ""
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "details" and ("class", "faq-item") in attrs:
            self.inside = True
        elif self.inside and tag in ("summary", "p"):
            self.tag, self.text = tag, []

    def handle_endtag(self, tag: str) -> None:
        if tag == "details":
            self.inside = False
            self.question = ""
        elif self.inside and tag == self.tag:
            text = " ".join("".join(self.text).split())
            if tag == "summary":
                self.question = text
            else:
                self.answers[self.question] = text
            self.tag = ""

    def handle_data(self, data: str) -> None:
        if self.tag:
            self.text.append(data)


class PrivacyTest(unittest.TestCase):
    def test_homepages_link_to_privacy_index_and_browser_policy(self) -> None:
        for path, label in (("index.html", "Privacy policy"),
                            ("ru/index.html", "Политика конфиденциальности")):
            with self.subTest(page=path):
                footer = re.search(r"<footer\b[^>]*>(.*?)</footer>", read(path), re.S)
                self.assertIsNotNone(footer)
                self.assertIn(f'<a href="privacy/">{label}</a>', footer.group(1))
                self.assertIn(f'<a href="/privacy/browser/">{label}</a>', read(path))

    def test_privacy_directory_links_to_standalone_policies(self) -> None:
        directory = read("privacy/index.html")
        for product in PRIVACY_PRODUCTS:
            with self.subTest(product=product):
                self.assertIn(f'href="{product}/"', directory)
                page = read(f"privacy/{product}/index.html")
                self.assertIn('href="../"', page)
                self.assertIn("Privacy policy", page_title(f"privacy/{product}/index.html"))
                self.assertIn("<h2>Contact</h2>", page)

    def test_privacy_alias_serves_the_same_english_pages(self) -> None:
        self.assertEqual((ROOT / "ru/privacy").readlink(), Path("../privacy"))
        for path in PRIVACY_PAGES:
            with self.subTest(page=path):
                self.assertTrue((ROOT / "ru" / path).samefile(ROOT / path))
                page = read(path)
                url = "https://coddy.dev/" + path.removesuffix("index.html")
                self.assertIn('<html lang="en"', page)
                self.assertIn(f'<link rel="canonical" href="{url}"', page)
                self.assertEqual(json_ld(path)[0]["url"], url)
                self.assertNotRegex(page.lower(), r'<meta[^>]+http-equiv=["\']refresh')
                self.assertNotRegex(page.lower(), r'window\.location|location\.replace')

    def test_browser_privacy_disclosures(self) -> None:
        page = read("privacy/browser/index.html")
        for text in ("Privacy policy of Coddy for Browser", "An HTTP connection",
                     "Where data goes", "What stays on your device",
                     "What the extension does not do", "Contact"):
            with self.subTest(text=text):
                self.assertIn(text, page)

    def test_mobile_credential_disclosures(self) -> None:
        page = read("privacy/mobile/index.html")
        for text in ("Android Keystore", "session-only credentials expire", "Forget server",
                     "Revoke the token on the server", "On iOS"):
            with self.subTest(text=text):
                self.assertIn(text, page)
        self.assertNotIn("store remote server tokens in WebView local storage", page)

    def test_mobile_zip_disclosures(self) -> None:
        page = read("privacy/mobile/index.html")
        for text in ("Coddy previews ZIP files on your device",
                     "Coddy sends the entire archive to that server for preview, before you confirm the import",
                     "Previewing or importing a ZIP does not by itself send it to an AI model",
                     "Coddy does not encrypt exported ZIP files",
                     "the storage provider you choose receives the archive",
                     "Removing the app does not delete the original ZIP, exported files or copies sent to a remote server or another app"):
            with self.subTest(text=text):
                self.assertIn(text, page)

    def test_response_report_disclosures(self) -> None:
        for product, repo, opener in (("mobile", "coddy-mobile", "embedded WebView"),
                                      ("agent", "coddy-agent", "external browser")):
            with self.subTest(product=product):
                page = read(f"privacy/{product}/index.html")
                for text in ("Reports to the Coddy Project",
                             "your report will be public" if product == "mobile" else "the report will be public",
                             "not prefilled",
                             f"https://github.com/coddy-project/{repo}/issues/new",
                             opener,
                             "No GitHub content loads",
                             "requires a GitHub account",
                             "do not file a public issue about a private matter",
                             "GitHub General Privacy Statement"):
                    self.assertIn(text, page)
                self.assertNotIn("coddy.dev/api/response-reports", page)
                self.assertNotIn("receipt id", page)
        page = read("privacy/mobile/index.html")
        self.assertIn("nonpersistent", page)
        page = read("privacy/browser/index.html")
        self.assertIn("The extension itself has no reporting feature", page)
        self.assertIn("public GitHub issue form", page)


class RussianBuildTest(unittest.TestCase):
    def test_committed_pages_match_the_builder(self) -> None:
        for source, target in build_ru.PAGES.items():
            with self.subTest(page=target):
                built, _ = build_ru.build(source)
                self.assertTrue(read(target) == built, f"{target} is out of date, run python3 scripts/build_ru.py")

    def test_attributes_of_self_closing_tags_are_translated(self) -> None:
        # <img ... /> goes through handle_startendtag, which kept the English
        # alt of every poster and of the logo on the Russian page.
        built, _ = build_ru.build("index.html")
        for img in re.findall(r"<img\b[^>]*/>", built):
            alt = re.search(r'alt="([^"]*)"', img)
            if alt and html.unescape(alt.group(1)) in build_ru.ATTRIBUTE_TRANSLATIONS:
                self.fail(f"untranslated alt on the Russian page: {alt.group(1)}")

    def test_every_table_entry_is_used(self) -> None:
        used: set[str] = set()
        for source in build_ru.PAGES:
            used |= build_ru.build(source)[1]
        self.assertEqual(sorted(set(TRANSLATIONS) - used), [], "no page has these fragments, remove the translations")
        self.assertEqual(sorted(build_ru.PRESERVE - used), [], "no page has these names, remove them from ru_preserve.txt")

    def test_table_entries_are_normalized(self) -> None:
        for source, translation in TRANSLATIONS.items():
            with self.subTest(source=source):
                self.assertEqual(source, build_ru.normalize(source), "the builder never matches a key like this")
                self.assertTrue(translation, "empty translation")
                self.assertEqual(translation, translation.strip())
        self.assertEqual(sorted(build_ru.PRESERVE & set(TRANSLATIONS)), [], "a name is both kept and translated")


class LinuxPackagesTest(unittest.TestCase):
    def test_linux_tabs_use_signed_repositories(self) -> None:
        for path in ("index.html", "ru/index.html"):
            page = read(path)
            for fmt, manager, config, count in (("deb", "apt", "coddy.list", 3), ("rpm", "dnf", "coddy.repo", 2)):
                with self.subTest(page=path, package=fmt):
                    self.assertIn(f'data-copy-for="cmd-{fmt}"', page)
                    block = page.split(f'class="repo-setup" id="cmd-{fmt}">', 1)[1].split('</div>', 1)[0]
                    text = html.unescape(re.sub(r'<[^>]+>', '', block))
                    steps = text.split("\n\n")
                    self.assertEqual(len(steps), count)
                    for step in steps:
                        self.assertTrue(step.startswith("# "))
                    self.assertIn(f"https://repo.coddy.dev/{config}", steps[-2])
                    self.assertNotIn("&&", text)
                    commands = [f"sudo {manager} install coddy"]
                    if fmt == "deb":
                        self.assertEqual(steps[0].splitlines()[1:], [
                            "curl -fsSLO https://repo.coddy.dev/coddy.asc",
                            "sudo install -Dm644 coddy.asc /etc/apt/keyrings/coddy.asc",
                        ])
                        commands.insert(0, "sudo apt update")
                    label = "Установить Coddy" if path.startswith("ru/") else "Install Coddy"
                    self.assertEqual(steps[-1].splitlines()[0], f"# {label}")
                    self.assertEqual(steps[-1].splitlines()[1:], commands)


class LayoutTest(unittest.TestCase):
    def test_copy_button_does_not_cover_the_command(self) -> None:
        # The Copy button sits over the top right corner of each command block,
        # which reserves room for it: beside the command, wide enough for the
        # widest label of the page's language, or on a phone a row above it.
        # Копировать and Скопировано are wider than Copy and Copied, and the
        # phone rule once cut the room to 52px, so the button covered the end
        # of the command.
        css = read("styles.css")
        rooms = {
            "index.html": re.search(r"\n\.install-code \{[^}]*--copy-room: (\d+)px", css),
            "ru/index.html": re.search(r'html\[lang="ru"\] \.install-code \{[^}]*--copy-room: (\d+)px', css),
        }
        for path, room in rooms.items():
            with self.subTest(page=path):
                self.assertIsNotNone(room, "the command blocks reserve no room for the Copy label")
                page = read(path)
                labels = re.findall(r'class="install-copy"[^>]*>([^<]+)<', page) + re.findall(r'btn\.textContent = "([^"]+)"', page)
                widest = max(len(label) for label in labels)
                # about 7.5px a letter at 12px, 20px of padding, the border and the 8px inset
                self.assertGreaterEqual(int(room.group(1)), round(widest * 7.5 + 30))
        row = re.search(r"\n\.install-code \{[^}]*--copy-row: (\d+)px", css)
        self.assertIsNotNone(row, "the command blocks reserve no row for the Copy button")
        # the 8px inset, a line of 12px text, 12px of padding, the border and a gap
        self.assertGreaterEqual(int(row.group(1)), 8 + 15 + 12 + 2 + 4)
        for rule in re.findall(r"\.install-code pre \{([^}]*)\}", css):
            paddings = dict(re.findall(r"(padding(?:-top|-right)?): ([^;]+);", rule))
            if not paddings:
                continue
            with self.subTest(rule=" ".join(rule.split())):
                beside = "var(--copy-room)" in paddings.get("padding", "") + paddings.get("padding-right", "")
                above = paddings.get("padding-top") == "var(--copy-row)"
                self.assertTrue(beside or above, "a command block rule reserves no room for the Copy button")

    def test_long_commands_in_faq_answers_wrap(self) -> None:
        # An inline command is one unbreakable word to the grid of the FAQ,
        # which sized its column to the longest one: at 320px the docker run
        # answer pushed the page 20px wider than the window.
        css = read("styles.css")
        rule = re.search(r"\n\.faq-item code \{([^}]*)\}", css)
        self.assertIsNotNone(rule)
        self.assertIn("overflow-wrap: anywhere", rule.group(1))


class TypographyTest(unittest.TestCase):
    def assert_absent(self, path: str, text: str, forbidden: dict[str, str]) -> None:
        for needle, reason in forbidden.items():
            index = text.find(needle)
            self.assertEqual(index, -1, f"{path}: {reason} {needle!r} in ...{around(text, index)}...")

    def test_russian_copy(self) -> None:
        for path in (*RUSSIAN_PAGES, "scripts/ru_translations.tsv", "scripts/build_ru.py", "sitemap.xml", "nav.js"):
            with self.subTest(path=path):
                text = read(path)
                self.assert_absent(path, text, FORBIDDEN_CHARACTERS)
                self.assert_absent(path, text.lower(), FORBIDDEN_RUSSIAN_WORDS)

    def test_english_copy(self) -> None:
        for path in (*build_ru.PAGES, *PRIVACY_PAGES, "404.html", "README.md"):
            with self.subTest(path=path):
                self.assert_absent(path, read(path), FORBIDDEN_CHARACTERS)

    def test_spacing_around_inline_elements(self) -> None:
        for path in SITE_PAGES:
            text = read(path)
            with self.subTest(path=path):
                for pattern, problem in ((GLUED_TO_INLINE, "no space after"), (SPACE_BEFORE_PUNCTUATION, "a space before punctuation after")):
                    match = pattern.search(text)
                    self.assertIsNone(match, f"{path}: {problem} an inline element in ...{around(text, match.start()) if match else ''}...")


class SitemapTest(unittest.TestCase):
    def test_every_page_is_listed_with_its_title(self) -> None:
        ns = {
            "s": "http://www.sitemaps.org/schemas/sitemap/0.9",
            "image": "http://www.google.com/schemas/sitemap-image/1.1",
        }
        listed = {}
        for url in ET.parse(ROOT / "sitemap.xml").getroot().findall("s:url", ns):
            path = url.findtext("s:loc", namespaces=ns).removeprefix("https://coddy.dev/") + "index.html"
            listed[path] = url.findtext("image:image/image:title", namespaces=ns)
        self.assertEqual(sorted(listed), sorted(SITE_PAGES))
        for path, title in listed.items():
            with self.subTest(page=path):
                self.assertEqual(title, page_title(path))


class SocialPreviewTest(unittest.TestCase):
    def test_localized_cards(self) -> None:
        for path in (*build_ru.PAGES, *RUSSIAN_PAGES):
            with self.subTest(page=path):
                tags = dict(re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]+)"', read(path)))
                language = "ru" if path in RUSSIAN_PAGES else "en"
                card = "compare" if "compare/" in path else "flight"
                if path in ("compare/index.html", "ru/compare/index.html"):
                    card = "compare-2026-12"
                image = f"assets/og-{card}-{language}.jpg"
                self.assertEqual(tags["og:url"], "https://coddy.dev/" + path.removesuffix("index.html"))
                version = {"flight": 3, "compare": 2, "compare-2026-12": 1}[card]
                self.assertEqual(tags["og:image"], f"https://coddy.dev/{image}?v={version}")
                self.assertTrue((ROOT / image).is_file())
                self.assertEqual(tags["twitter:card"], "summary_large_image")
                for key in ("title", "description", "image", "image:alt"):
                    self.assertEqual(tags[f"twitter:{key}"], tags[f"og:{key}"])


class StructuredDataTest(unittest.TestCase):
    def test_every_page_carries_valid_json_ld(self) -> None:
        for path in SITE_PAGES:
            with self.subTest(page=path):
                self.assertTrue(json_ld(path))

    def test_faq_answers_match_the_page(self) -> None:
        faq = next(node for node in json_ld("index.html")[0]["@graph"] if node.get("@type") == "FAQPage")
        structured = {item["name"]: item["acceptedAnswer"]["text"] for item in faq["mainEntity"]}
        parser = FaqParser()
        parser.feed(read("index.html"))
        self.assertEqual(len(faq["mainEntity"]), len(parser.answers))
        self.assertEqual(structured, parser.answers)


if __name__ == "__main__":
    unittest.main()

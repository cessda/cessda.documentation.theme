"""Browser regression for issue #10.

Requires the Dart Sass CLI on PATH, Python Playwright, and Chromium:
    python -m playwright install chromium
    python _tests/test_table_links.py

Set CHROMIUM_PATH to use an existing Chromium executable.
The fixture uses the same Sass imports and table wrapper markup as the theme.
"""
import os
from pathlib import Path
import subprocess
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
LONG_URL = "https://example.invalid/" + "long_identifier_" * 28


def compile_theme(scheme):
    # Equivalent to the Sass imports in just-the-docs.scss.liquid (no logo).
    source = "\n".join(
        f'@import "{name}";'
        for name in ("support/support", f"color_schemes/{scheme}", "modules", "custom/custom")
    )
    result = subprocess.run(
        ["sass", "--load-path", str(ROOT / "_sass"), "--stdin"],
        input=source,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


class TestTableLinks(unittest.TestCase):
    def test_links_wrap_without_altering_table_scroll(self):
        with sync_playwright() as playwright:
            executable = os.getenv("CHROMIUM_PATH")
            options = {"executable_path": executable} if executable else {}
            browser = playwright.chromium.launch(**options)
            try:
                for scheme in ("light", "dark", "cessda"):
                    css = compile_theme(scheme)
                    for width in (390, 768, 1280):
                        with self.subTest(scheme=scheme, width=width):
                            page = browser.new_page(viewport={"width": width, "height": 900})
                            try:
                                page.set_content(f"""
                                    <style>{css}</style>
                                    <div class="main">
                                      <div class="main-content-wrap">
                                        <div class="main-content">
                                          <p><a id="outside" href="#outside">ordinary link</a></p>
                                          <div class="table-wrapper" id="links">
                                            <table><thead><tr><th>Reference</th><th>Year</th></tr></thead>
                                              <tbody><tr><td><a id="long" href="{LONG_URL}">{LONG_URL}</a></td>
                                              <td>2026</td></tr></tbody>
                                            </table>
                                          </div>
                                          <div class="table-wrapper" id="wide">
                                            <table><tbody><tr>{'<td>Column</td>' * 12}</tr></tbody></table>
                                          </div>
                                        </div>
                                      </div>
                                    </div>
                                """)
                                result = page.evaluate("""() => {
                                    const wrapper = document.querySelector('#links');
                                    const wide = document.querySelector('#wide');
                                    const link = document.querySelector('#long');
                                    return {
                                        overflow: wrapper.scrollWidth - wrapper.clientWidth,
                                        wideOverflow: wide.scrollWidth - wide.clientWidth,
                                        lineCount: link.getClientRects().length,
                                        outside: getComputedStyle(document.querySelector('#outside')).whiteSpace,
                                        href: link.getAttribute('href'),
                                        text: link.textContent,
                                    };
                                }""")
                                self.assertLessEqual(result["overflow"], 1, result)
                                self.assertGreater(result["lineCount"], 1, result)
                                self.assertGreater(result["wideOverflow"], 0, result)
                                self.assertEqual(result["outside"], "nowrap")
                                self.assertEqual(result["href"], LONG_URL)
                                self.assertEqual(result["text"], LONG_URL)
                                page.locator("#outside").focus()
                                page.keyboard.press("Tab")
                                self.assertEqual(page.evaluate("document.activeElement.id"), "long")
                            finally:
                                page.close()
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()

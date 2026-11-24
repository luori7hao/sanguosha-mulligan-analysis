"""Small HTML allowlist tests; never write a research article or site output."""
import importlib.util
from html.parser import HTMLParser
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('sgs_build', ROOT / 'scripts' / 'build.py')
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)


class Tags(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class ArticleSanitizerTests(unittest.TestCase):
    def test_executable_and_obfuscated_urls_are_removed(self):
        urls = ['javascript:alert(1)', ' JaVaScRiPt:alert(1)',
                'java&#x09;script:alert(1)', 'java&#10;script:alert(1)',
                'javascript&#58;alert(1)', 'data:text/html,bad', 'vbscript:bad',
                'file:///tmp/local', '//example.org/image.png', 'https://[broken']
        for url in urls:
            with self.subTest(url=url):
                html = build.sanitize_article_html(f'<a href="{url}">text</a><img src="{url}" alt="image">')
                self.assertEqual(Tags(html).tags, [('a', {}), ('img', {'alt': 'image'})])
                self.assertIn('text', html)

    def test_safe_http_relative_and_footnote_urls_survive(self):
        urls = ['https://example.org/path?a=1&amp;b=2', 'http://example.org/',
                '../research/notes.html#proof', 'assets/diagram.png',
                '/docs/index.html', '#research-fn1', '?view=table']
        for url in urls:
            with self.subTest(url=url):
                source = f'<a href="{url}">source</a><img src="{url}" alt="image">'
                self.assertEqual(Tags(build.sanitize_article_html(source)).tags, Tags(source).tags)

    def test_event_css_and_unlisted_attributes_are_removed(self):
        html = build.sanitize_article_html(
            '<p onclick="bad()" style="color:red" data-action="bad">'
            '<img src="images/a.png" OnErRoR="bad()" srcset="bad" style="width:2px" alt="a &amp; b">'
            '<span class="math inline" onmouseover="bad()">\\(x &lt; 2\\)</span></p>')
        self.assertEqual(Tags(html).tags, [
            ('p', {}), ('img', {'src': 'images/a.png', 'alt': 'a & b'}),
            ('span', {'class': 'math inline'})])
        self.assertIn('\\(x &lt; 2\\)', html)

    def test_foreign_and_active_subtrees_comments_are_discarded(self):
        html = build.sanitize_article_html(
            '<p>before</p><!-- hidden --><script>alert(1)</script>'
            '<style>body{display:none}</style><svg><a href="https://example.org/">foreign</a></svg>'
            '<iframe src="https://example.org/"></iframe><form><p>form</p></form><p>after</p>')
        self.assertEqual(html, '<p>before</p><p>after</p>')

    def test_math_code_footnotes_headings_and_tables_are_retained(self):
        html = ('<h2 id="research-proof">Proof</h2><span class="math display">\\[x &lt; y\\]</span>'
                '<pre class="sourceCode"><code class="language-python">x &lt; 2</code></pre>'
                '<a href="#research-fn1" id="research-fnref1" class="footnote-ref" role="doc-noteref"><sup>1</sup></a>'
                '<section class="footnotes" role="doc-endnotes"><ol><li id="research-fn1">'
                '<p>Note <a href="#research-fnref1" class="footnote-back" role="doc-backlink">back</a></p>'
                '</li></ol></section><table><caption>Data</caption><thead><tr><th scope="col">n</th></tr></thead>'
                '<tbody><tr><td colspan="2">1</td></tr></tbody></table>')
        self.assertEqual(build.sanitize_article_html(html), html)

    def test_attribute_quotes_and_unclosed_safe_tags_are_serialized(self):
        html = build.sanitize_article_html('<p title="&quot; onclick=&quot;bad">&lt;script&gt;<em>text')
        self.assertEqual(Tags(html).tags, [('p', {'title': '" onclick="bad'}), ('em', {})])
        self.assertTrue(html.endswith('</em></p>'))
        self.assertIn('&lt;script&gt;', html)

    @unittest.skipUnless(shutil.which('pandoc'), 'System Pandoc is not installed')
    def test_real_pandoc_output_is_sanitized_without_losing_research_markup(self):
        source = r'''# Proof

[bad](javascript:alert(1)) [safe](https://example.org/) [local](notes.html#proof)

![image](images/missing.png){onerror="alert(1)" style="width:2px"}

$\Pr(X\ge 1)$ and `x < 2`.[^note]

| n | p |
|---|---|
| 1 | 1 |

[^note]: A note.
'''
        with tempfile.TemporaryDirectory() as directory:
            article = Path(directory) / 'fixture.md'
            article.write_text(source, encoding='utf-8')
            with patch.object(build, 'ARTICLE', article):
                html = build.article_html(shutil.which('pandoc'))
        tags = Tags(html).tags
        bad_link = next(attrs for tag, attrs in tags if tag == 'a')
        self.assertNotIn('href', bad_link)
        self.assertTrue(any(tag == 'a' and attrs.get('href') == 'https://example.org/' for tag, attrs in tags))
        self.assertTrue(any(tag == 'a' and attrs.get('href') == 'notes.html#proof' for tag, attrs in tags))
        self.assertTrue(any(tag == 'img' and attrs.get('src') == 'images/missing.png' for tag, attrs in tags))
        self.assertFalse(any(name.startswith('on') or name == 'style' for _, attrs in tags for name in attrs))
        self.assertIn('class="math inline"', html)
        self.assertIn('role="doc-endnotes"', html)
        self.assertIn('research-fn1', html)
        for tag in ['h2', 'code', 'table']:
            self.assertTrue(any(name == tag for name, _ in tags))


if __name__ == '__main__':
    unittest.main()

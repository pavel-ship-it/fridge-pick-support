#!/usr/bin/env python3
"""Builds the Fridge Pick website into ../docs (served by GitHub Pages from main:/docs).

Edit the sources in site/ (templates/, content/, assets/, config.json) and run:
    python3 site/build.py
Needs: jinja2, markdown  (pip install jinja2 markdown)
"""
import json, os, re, shutil, hashlib, html, glob, datetime
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'docs')
CFG = json.load(open(os.path.join(HERE, 'config.json')))
BASE_URL, BASE_PATH = CFG['base_url'], CFG['base_path']
STORES = CFG['stores']


def rel(u):
    return BASE_PATH + u


def abs_(u):
    return BASE_URL + BASE_PATH + u


T = dict(
    locale='en_US',
    skip='Skip to content', nav_label='Main', footer_nav='Site',
    crumbs_label='Breadcrumb', nav_home='Home', nav_features='Features', nav_manual='Manual',
    nav_support='Support', nav_privacy='Privacy Policy', nav_terms='Terms of Use', nav_credits='Photo Credits', nav_articles='Articles',
    home='/', manual='/manual/', support='/support', privacy='/privacy', terms='/terms', credits='/credits', articles='/articles/',
    footer_tagline='Quick meal ideas from what’s in your fridge. Works offline, no account needed.',
    footer_contact='Questions or ideas?',
    og_alt='Fridge Pick: What can I cook right now? quick dishes from what’s in your fridge',
    badge_apple_small='Download on the', badge_google_small='Get it on',
    soon_both='Coming soon to the App Store and Google Play.', soon_play='Coming soon to Google Play.',
    soon_apple='Coming soon to the App Store.',
    dev_url='https://pavel-ship-it.github.io/', dev_link='More apps by Pavel Yakimenko', dev_support='https://pavel-ship-it.github.io/support',
)

URLS = {
    'home': '/', 'manual': '/manual/', 'support': '/support',
    'privacy': '/privacy', 'terms': '/terms', 'credits': '/credits',
}

PAGES = {
    'home': dict(title='Fridge Pick: Quick Meal Ideas from What’s in Your Fridge (iPhone; Android coming soon)',
                 og_title='Fridge Pick: Quick Meal Ideas',
                 description='Tick what’s in your fridge and Home shows what you can cook right now. A cookbook built around 15-minute dishes, I’m hungry suggestions, a week plan and a shopping list. Metric or imperial units. Offline, no account.'),
    'manual': dict(title='Fridge Pick User Manual: How to Use Every Feature', crumb='User manual',
                   description='Step-by-step guide to Fridge Pick: first setup, the quick tour, Home, the Cookbook, My fridge and individual fruits, Seasonal, units, dish pages, sharing recipe cards, I’m hungry, week plan, shopping list, kitchen, iCloud sync and backup, and FAQ.'),
    'support': dict(title='Support – Fridge Pick', crumb='Support',
                    description='Get help with Fridge Pick: contact the developer, report a bug, and read answers about your data, offline use, allergen labels and dish photos.'),
    'privacy': dict(title='Privacy Policy – Fridge Pick', crumb='Privacy Policy',
                    description='Fridge Pick collects no data. It works fully offline and has no accounts, analytics or ads. Your data can be backed up only to your own iCloud or Google account, and I can’t access it.'),
    'terms': dict(title='Terms of Use – Fridge Pick', crumb='Terms of Use',
                  description='Terms of use for the Fridge Pick app for iPhone (Android version coming soon): license, reference-only recipe and nutrition content, allergen disclaimer and photo licenses.'),
    'credits': dict(title='Photo Credits – Fridge Pick', crumb='Photo Credits',
                    description='Authors and licenses of the dish photos used in Fridge Pick, from Wikimedia Commons (Creative Commons), Unsplash and Pexels, including photos used in earlier app versions.'),
}


def strip_tags(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s))).strip()


def ld(obj):
    s = json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
    return Markup(s.replace('</', '<\\/'))


def out_path(url):
    p = url.lstrip('/')
    if p == '' or p.endswith('/'):
        return os.path.join(OUT, p, 'index.html')
    return os.path.join(OUT, p + '.html')


FRONT_MATTER = re.compile(r'\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)', re.S)


def split_front_matter(src, path):
    """Returns (meta dict, body). Files without front matter get ({}, src).

    Supports the flat key: value subset of YAML used by this site (optionally quoted values,
    # comment lines). Anything else in the block is a build error.
    """
    m = FRONT_MATTER.match(src)
    if not m:
        if src.startswith('---'):
            raise SystemExit(f'{path}: front matter starts with --- but has no closing ---')
        return {}, src
    meta = {}
    for n, line in enumerate(m.group(1).splitlines(), 2):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        kv = re.match(r'^([A-Za-z_][A-Za-z0-9_-]*):(?:[ \t]+(.*))?$', line)
        if not kv:
            raise SystemExit(f'{path}:{n}: cannot parse front matter line {line!r} (expected "key: value")')
        key, val = kv.group(1), (kv.group(2) or '').strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in '\'"':
            val = val[1:-1]
        if key in meta:
            raise SystemExit(f'{path}:{n}: duplicate front matter key {key!r}')
        meta[key] = val
    return meta, src[m.end():]


def render_md(src):
    src = re.sub(r"\{\{\s*'([^']+)'\s*\|\s*relative_url\s*\}\}", lambda m: rel(m.group(1)), src)
    body = markdown.markdown(src, extensions=['tables', 'sane_lists'])
    body = body.replace('<table>', '<div class="table-wrap"><table>').replace('</table>', '</table></div>')
    body = body.replace('<a href="http', '<a rel="noopener" href="http')
    return body


def md_page(key):
    path = os.path.join(HERE, 'content', 'en', key + '.md')
    _, src = split_front_matter(open(path, encoding='utf-8').read(), os.path.relpath(path, ROOT))
    return f'<article class="wrap narrow doc">\n{render_md(src)}\n</article>'


ARTICLES_DIR = os.path.join(HERE, 'content', 'en', 'articles')
SLUG_RE = re.compile(r'\A[a-z0-9]+(?:-[a-z0-9]+)*\Z')
DATE_RE = re.compile(r'\A\d{4}-\d{2}-\d{2}\Z')
ARTICLE_KEYS = {'title', 'description', 'date', 'updated', 'image', 'faq'}


def check_date(path, key, val):
    if not DATE_RE.match(val):
        raise SystemExit(f'{path}: front matter {key} must be YYYY-MM-DD, got {val!r}')
    try:
        datetime.date.fromisoformat(val)
    except ValueError:
        raise SystemExit(f'{path}: front matter {key} is not a real date: {val!r}')
    return val


def load_articles():
    """Reads site/content/en/articles/<slug>.md. Newest first (by date); undated articles last, by slug."""
    articles = []
    for path in sorted(glob.glob(os.path.join(ARTICLES_DIR, '*.md'))):
        relp = os.path.relpath(path, ROOT)
        slug = os.path.basename(path)[:-3]
        if not SLUG_RE.match(slug):
            raise SystemExit(f'{relp}: article file name must be a slug of lowercase letters, digits and hyphens')
        meta, src = split_front_matter(open(path, encoding='utf-8').read(), relp)
        missing = [k for k in ('title', 'description') if not meta.get(k, '').strip()]
        if missing:
            raise SystemExit(f'{relp}: missing required front matter: {", ".join(missing)} '
                             '(each article needs title and description between --- lines at the top)')
        unknown = sorted(set(meta) - ARTICLE_KEYS)
        if unknown:
            print(f'warning: {relp}: ignoring unknown front matter: {", ".join(unknown)}')
        for k in ('date', 'updated'):
            if meta.get(k):
                check_date(relp, k, meta[k])
        image = meta.get('image') or None
        if image and not (image.startswith('/') or image.startswith('https://')):
            raise SystemExit(f'{relp}: front matter image must be a site path starting with / or an https:// URL')
        body = render_md(src)
        faq = faq_items(relp, body, meta['faq'].strip()) if meta.get('faq') else None
        # The page adds the title as <h1>; drop a leading Markdown "# Title" so it is not repeated.
        body = re.sub(r'\A\s*<h1[^>]*>.*?</h1>\s*', '', body, count=1, flags=re.S)
        articles.append(dict(slug=slug, url=f'/articles/{slug}/', title=meta['title'].strip(),
                             description=meta['description'].strip(), date=meta.get('date') or None,
                             updated=meta.get('updated') or None, image=image, body=body, faq=faq))
    dated = sorted([a for a in articles if a['date']], key=lambda a: (a['date'], a['slug']), reverse=True)
    undated = [a for a in articles if not a['date']]
    return dated + undated


def faq_items(relp, body, heading):
    """Q&A pairs for FAQPage JSON-LD, read from the rendered article so the schema always matches the visible text.

    The front matter key faq names an <h2>. Each <h3> under it is a question; the text up to the next <h3>/<h2>
    is its answer, or up to the first <hr> (Markdown ---) if one comes first. Text between the <h2> and the
    first <h3> is not part of the FAQ.
    """
    for sec in re.split(r'(?=<h2[ >])', body):
        m = re.match(r'<h2[^>]*>(.*?)</h2>', sec, flags=re.S)
        if not m or strip_tags(m.group(1)) != heading:
            continue
        parts = re.split(r'<h3[^>]*>(.*?)</h3>', sec[m.end():], flags=re.S)
        # A horizontal rule (Markdown ---) ends an answer, so a CTA or sign-off placed after
        # the FAQ's last question, below the rule, is not pulled into the FAQPage JSON-LD.
        items = [(strip_tags(parts[i]), strip_tags(re.split(r'<hr\b[^>]*>', parts[i + 1], maxsplit=1)[0]))
                 for i in range(1, len(parts) - 1, 2)]
        items = [(q, a) for q, a in items if q and a]
        if not items:
            raise SystemExit(f'{relp}: faq section {heading!r} has no <h3> question with an answer')
        return items
    raise SystemExit(f'{relp}: front matter faq: no "## {heading}" heading in the article')


def faq_ld(a):
    return {'@context': 'https://schema.org', '@type': 'FAQPage', 'inLanguage': 'en', 'url': abs_(a['url']),
            'mainEntity': [{'@type': 'Question', 'name': q,
                            'acceptedAnswer': {'@type': 'Answer', 'text': ans}} for q, ans in a['faq']]}


def image_url(image):
    if not image:
        return abs_('/assets/img/og-en.jpg')
    return image if image.startswith('https://') else abs_(image)


def article_ld(a):
    obj = {
        '@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': a['title'],
        'description': a['description'], 'inLanguage': 'en', 'url': abs_(a['url']),
        'mainEntityOfPage': {'@type': 'WebPage', '@id': abs_(a['url'])},
        'image': image_url(a['image']),
        'author': {'@type': 'Person', 'name': 'Pavel Yakimenko'},
        'publisher': {'@type': 'Person', 'name': 'Pavel Yakimenko'},
        'about': {'@id': abs_(T['home'] + '#app')},
    }
    if a['date']:
        obj['datePublished'] = a['date']
    obj['dateModified'] = a['updated'] or a['date'] or CFG['lastmod']
    return obj


def check_en(path, text):
    """English-only site. No /ru/ pages."""
    if '/ru/' in text or re.search(r'hreflang="ru"', text):
        raise SystemExit(f'/ru/ or Russian hreflang leftover on {path}')


def main():
    env = Environment(loader=FileSystemLoader([os.path.join(HERE, 'templates'), os.path.join(HERE, 'content')]),
                      autoescape=select_autoescape(['html']), trim_blocks=False, lstrip_blocks=False)
    css = open(os.path.join(HERE, 'assets', 'site.css'), 'rb').read()
    icon_bits = b''.join([
        open(os.path.join(HERE, f), 'rb').read()
        for f in ('favicon.ico', 'favicon.png', 'apple-touch-icon.png',
                  os.path.join('assets', 'img', 'icon-192.webp'),
                  os.path.join('assets', 'img', 'icon-512.jpg'),
                  os.path.join('assets', 'img', 'og-en.jpg'))
    ])
    articles = load_articles()
    env.globals.update(rel=rel, abs=abs_, stores=STORES, has_articles=bool(articles),
                       css_version=hashlib.md5(css).hexdigest()[:8],
                       icon_version=hashlib.md5(icon_bits).hexdigest()[:8])

    # fresh output (keep nothing stale)
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(HERE, 'assets'), os.path.join(OUT, 'assets'))
    for f in ('favicon.ico', 'favicon.png', 'apple-touch-icon.png'):
        shutil.copy(os.path.join(HERE, f), OUT)
    open(os.path.join(OUT, '.nojekyll'), 'w').close()

    sitemap = []

    def write_page(env, page, body, url):
        html_out = env.get_template('base.html').render(body=Markup(body), lang='en', t=T, page=page)
        check_en(url, html_out)
        p = out_path(url)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8').write(html_out)
    faq = json.load(open(os.path.join(HERE, 'content', 'en', 'faq.json'), encoding='utf-8'))
    for key, meta in PAGES.items():
        url = URLS[key]
        page = dict(meta, url=url, kind=key, jsonld=[])
        if key != 'home':
            page['crumbs'] = [(T['nav_home'], T['home']), (meta['crumb'], url)]
            page['jsonld'].append(ld({
                '@context': 'https://schema.org', '@type': 'BreadcrumbList',
                'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': abs_(u)}
                                    for i, (n, u) in enumerate(page['crumbs'])]}))
        ctx = dict(lang='en', t=T, page=page, faq=faq)
        if key == 'home':
            page['jsonld'].insert(0, ld(home_ld(page)))
            body = env.get_template('en/home.html').render(**ctx)
        elif key in ('manual', 'support'):
            if key == 'manual':
                page['jsonld'].append(ld({
                    '@context': 'https://schema.org', '@type': 'FAQPage', 'inLanguage': 'en',
                    'mainEntity': [{'@type': 'Question', 'name': strip_tags(q['q']),
                                    'acceptedAnswer': {'@type': 'Answer', 'text': strip_tags(q['a'])}} for q in faq]}))
                page['jsonld'].append(ld({
                    '@context': 'https://schema.org', '@type': 'TechArticle', 'headline': meta['title'],
                    'description': meta['description'], 'inLanguage': 'en', 'url': abs_(url),
                    'dateModified': CFG['lastmod'], 'image': abs_('/assets/img/og-en.jpg'),
                    'author': {'@type': 'Person', 'name': 'Pavel Yakimenko'},
                    'about': {'@id': abs_(T['home'] + '#app')}}))
            body = env.get_template(f'en/{key}.html').render(**ctx)
        else:
            body = md_page(key)
        html_out = env.get_template('base.html').render(body=Markup(body), **ctx)
        check_en(url, html_out)
        p = out_path(url)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8').write(html_out)
        sitemap.append(key)

    # articles: /articles/ index + /articles/<slug>/ (only when there is at least one article)
    sitemap_extra = []
    if articles:
        url = T['articles']
        newest = max(a['updated'] or a['date'] or '' for a in articles) or CFG['lastmod']
        page = dict(title='Articles – Fridge Pick',
                    description='Articles about Fridge Pick: tips and ideas for cooking quick meals from what is in your fridge.',
                    url=url, kind='articles', jsonld=[],
                    crumbs=[(T['nav_home'], T['home']), (T['nav_articles'], url)])
        page['jsonld'].append(ld({
            '@context': 'https://schema.org', '@type': 'BreadcrumbList',
            'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': abs_(u)}
                                for i, (n, u) in enumerate(page['crumbs'])]}))
        body = env.get_template('articles_index.html').render(lang='en', t=T, page=page, articles=articles)
        write_page(env, page, body, url)
        sitemap_extra.append((url, newest, '0.6'))
        for a in articles:
            page = dict(title=f"{a['title']} – Fridge Pick", og_title=a['title'], description=a['description'],
                        url=a['url'], kind='article', og_type='article', jsonld=[], article=a,
                        crumbs=[(T['nav_home'], T['home']), (T['nav_articles'], T['articles']), (a['title'], a['url'])])
            if a['image']:
                page['og_image'] = image_url(a['image'])
            page['jsonld'].append(ld({
                '@context': 'https://schema.org', '@type': 'BreadcrumbList',
                'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': abs_(u)}
                                    for i, (n, u) in enumerate(page['crumbs'])]}))
            page['jsonld'].append(ld(article_ld(a)))
            if a['faq']:
                page['jsonld'].append(ld(faq_ld(a)))
            body = env.get_template('article.html').render(lang='en', t=T, page=page, a=a)
            write_page(env, page, body, a['url'])
            sitemap_extra.append((a['url'], a['updated'] or a['date'] or CFG['lastmod'], '0.7'))

    # 404 (noindex)
    page = dict(title='Page not found – Fridge Pick', description='This page does not exist. Go to the Fridge Pick home page, manual or support.',
                url='/404', kind='404', jsonld=[], robots='noindex')
    body = env.get_template('404.html').render(lang='en', t=T, page=page)
    html404 = env.get_template('base.html').render(body=Markup(body), lang='en', t=T, page=page)
    check_en('404.html', html404)
    open(os.path.join(OUT, '404.html'), 'w', encoding='utf-8').write(html404)

    prio = {'home': '1.0', 'manual': '0.9', 'support': '0.8', 'privacy': '0.4', 'terms': '0.3', 'credits': '0.3'}
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    entries = [(URLS[key], CFG['lastmod'], prio[key]) for key in sitemap] + sitemap_extra
    for u, lastmod, pr in entries:
        lines += ['  <url>', f'    <loc>{abs_(u)}</loc>', f'    <lastmod>{lastmod}</lastmod>',
                  f'    <priority>{pr}</priority>', '  </url>']
    lines.append('</urlset>')
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write('\n'.join(lines) + '\n')
    open(os.path.join(OUT, 'robots.txt'), 'w').write(
        f'User-agent: *\nAllow: /\n\nSitemap: {abs_("/sitemap.xml")}\n')
    print('built', len(sitemap) + len(sitemap_extra), 'pages + 404 into', OUT, f'({len(articles)} articles)')


def home_ld(page):
    feats = [
        'Home: what you can cook from what’s at home, with a glass tab bar (Home, Cookbook, Fridge, Plan)',
        'My fridge: tick the products you have, including individual fruits, and see dishes you can make now',
        'Seasonal dishes: an In season line on Home and a Seasonal filter, using the hemisphere of your region',
        'Units: Auto (from the phone), Metric or Imperial',
        'Quick dishes built around 15-minute dishes, with photos, recipes and nutrition per serving',
        "I'm hungry: answer a few quick questions and get 3–5 dish suggestions",
        'Week plan for the next 7 days with Fill week and replacement suggestions',
        'Shopping list built from your week plan, shareable as text',
        'Share any recipe as an image card',
        'Allergy filters (12 common allergens) and excluded ingredients',
        'Recipes adapt to your kitchen appliances, including an air fryer and a multicooker',
        'A friendly first setup and an optional quick tour of seven tips',
        'Your data syncs across your Apple devices through your own iCloud',
        'Favorites, your own dishes, works fully offline with no account',
    ]
    app = {
        '@type': 'MobileApplication', '@id': abs_(page['url'] + '#app'),
        'name': 'Fridge Pick: Quick Meal Ideas', 'alternateName': 'Fridge Pick',
        'description': page['description'], 'url': abs_(page['url']),
        'operatingSystem': 'iOS', 'applicationCategory': 'LifestyleApplication',
        'applicationSubCategory': 'Food & Drink', 'softwareVersion': '1.0.0',
        'image': abs_('/assets/img/icon-512.jpg'),
        'screenshot': [abs_(f'/assets/img/{n}-720.webp') for n in ('01_home', '08_cookbook', '02_recipe', '03_im_hungry', '05_week_plan', '06_shopping_list', '07_my_fridge', '09_settings_units')],
        'featureList': feats,
        'author': {'@type': 'Person', 'name': 'Pavel Yakimenko', 'email': 'mailto:dreamcomenull@gmail.com'},
        'publisher': {'@type': 'Person', 'name': 'Pavel Yakimenko'},
        'inLanguage': 'en',
    }
    same = [u for u in (STORES.get('app_store'), STORES.get('google_play')) if u]
    if same:
        app['sameAs'] = same
        if STORES.get('google_play'):
            app['installUrl'] = STORES['google_play']
    site = {'@type': 'WebSite', '@id': abs_(page['url'] + '#website'), 'name': 'Fridge Pick', 'url': abs_('/'),
            'inLanguage': 'en', 'publisher': {'@type': 'Person', 'name': 'Pavel Yakimenko'}}
    return {'@context': 'https://schema.org', '@graph': [site, app]}


# --- Security: per-page meta CSP (GitHub Pages cannot set headers). Inline <script> blocks are allowed by
# their sha256 hash, so editing a script just needs a rebuild. JSON-LD data blocks are not executed and need no hash.
# frame-ancestors is not supported in <meta> CSP, so it is intentionally absent.
def add_csp(out_dir):
    import base64, glob as _glob, hashlib, re as _re
    for path in _glob.glob(os.path.join(out_dir, '**', '*.html'), recursive=True):
        s = open(path, encoding='utf-8').read()
        if 'http-equiv="Content-Security-Policy"' in s:
            continue
        hashes = sorted({"'sha256-" + base64.b64encode(hashlib.sha256(m.group(1).encode('utf-8')).digest()).decode() + "'"
                         for m in _re.finditer(r'<script>(.*?)</script>', s, _re.S)})
        csp = ("default-src 'none'; script-src 'self' " + ' '.join(hashes) + "; style-src 'self'; img-src 'self'; "
               "font-src 'self'; connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'; "
               "upgrade-insecure-requests")
        meta = ('\n<meta http-equiv="Content-Security-Policy" content="' + csp + '">'
                '\n<meta name="referrer" content="no-referrer">')
        assert '<meta charset="utf-8">' in s, path
        s = s.replace('<meta charset="utf-8">', '<meta charset="utf-8">' + meta, 1)
        open(path, 'w', encoding='utf-8').write(s)


if __name__ == '__main__':
    main()
    add_csp(OUT)

"""Find relevant student-facing pages on a university's published website."""
import ipaddress
import re
import socket
from datetime import datetime, timezone
from urllib.parse import urldefrag, urljoin, urlsplit

import requests
import urllib3
import streamlit as st
from bs4 import BeautifulSoup
from summaries import key_points, page_text


WORDS = {
    "admissions": ("undergraduate admissions", "how to apply", "admissions", "admission", "apply", "prospective students", "admisiones", "zulassung"),
    "fees": ("tuition and fees", "tuition fees", "fees and funding", "tuition", "fees", "cost of attendance", "frais", "matrícula"),
    "scholarships": ("scholarships", "financial aid", "scholarship", "bursaries", "funding", "becas", "bourses"),
    "contacts": ("contact us", "contact", "directory", "kontakt", "contacto"),
    "news": ("newsroom", "university news", "latest news", "view all news", "news", "noticias", "actualités", "nachrichten"),
    "general": ("about us", "about the university", "about", "overview"),
}
GUIDANCE = {
    "fees": "Check the fee year, programme, currency and whether the amount is per credit, semester or year.",
    "scholarships": "Check eligibility, the closing date and whether the award needs a separate application.",
    "admissions": "Start with the programme and entry year, then check the application deadline and required documents.",
    "contacts": "Use the official directory to find the office for your programme or campus.",
    "news": "Look for a publication date on each announcement.",
    "general": "You can ask about admissions, fees, scholarships, contacts or recent news.",
}


def allowed(url, root):
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        return (parsed.scheme == "https" and not parsed.username and parsed.port in (None, 443)
                and (host == root or host.endswith("." + root)))
    except ValueError:
        return False


@st.cache_data(ttl=900, max_entries=96, show_spinner=False)
def fetch(url, root):
    for _ in range(5):
        if not allowed(url, root):
            raise ValueError("Outside university website")
        host = urlsplit(url).hostname
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
            raise ValueError("Website is not public")
        # Pin the checked address for this connection, preserving TLS hostname validation.
        parsed = urlsplit(url)
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        address = next((a for a in addresses if a[0] == socket.AF_INET), addresses[0])
        with urllib3.HTTPSConnectionPool(address[4][0], port=443, server_hostname=host,
                                         assert_hostname=host, cert_reqs="CERT_REQUIRED",
                                         ca_certs=requests.certs.where()) as pool:
            headers = {"Host": host, "Accept-Encoding": "identity",
                       "Accept": "text/html,application/xhtml+xml;q=0.9",
                       "User-Agent": "CampusGuide/1.0 (university student information reader)"}
            response = pool.urlopen("GET", requests.utils.requote_uri(path), headers=headers,
                                    redirect=False, retries=False, preload_content=False,
                                    timeout=urllib3.Timeout(connect=3, read=7))
            try:
                location = response.get_redirect_location()
                if location:
                    url = urljoin(url, location)
                    continue
                if response.status != 200 or "html" not in response.headers.get("Content-Type", "").lower():
                    raise ValueError("Website did not return an HTML page")
                body = response.read(3_000_001, decode_content=False)
                if len(body) > 3_000_000:
                    raise ValueError("Page too large")
                return url, body
            finally:
                response.close()
    raise ValueError("Too many redirects")


def topic_links(soup, base, root, topic):
    ranked = {}
    for link in soup.select("a[href]"):
        target = urldefrag(urljoin(base, link["href"]))[0]
        if not allowed(target, root) or target.rstrip("/") == base.rstrip("/"):
            continue
        label = " ".join(link.stripped_strings) or link.get("aria-label", "")
        if not label or len(label) > 150:
            continue
        path = urlsplit(target).path.lower().replace("-", " ").replace("_", " ")
        words = label.casefold()
        if topic in ("scholarships", "admissions", "fees") and (
            re.search(r"/(?:news|events?|stories)/", path) or "research" in target.lower() + words
        ):
            continue
        pattern = r"\b(?:" + "|".join(re.escape(t) for t in WORDS[topic]) + r")\b"
        score = (15 * (words in WORDS[topic]) + 7 * bool(re.search(pattern, words))
                 + 3 * bool(re.search(pattern, path)))
        if score and (target not in ranked or score > ranked[target][0]):
            ranked[target] = (score, label)
    return [(ranked[u][1], u) for u in sorted(ranked, key=lambda u: (-ranked[u][0], len(urlsplit(u).path)))[:5]]


@st.cache_data(ttl=900, max_entries=128, show_spinner=False)
def discover(home, topic, domain="", exact_page=False):
    root = domain or urlsplit(home).hostname.removeprefix("www.")
    page, body = fetch(home, root)
    soup = BeautifulSoup(body, "html.parser")
    links = topic_links(soup, page, root, topic)
    # Tuition and aid pages are often one level below Admissions.
    deep_link = exact_page or bool(urlsplit(home).path.strip("/")) or (topic == "news" and urlsplit(page).hostname.split(".")[0] in ("news", "newsroom"))
    if not deep_link and not links and topic in ("admissions", "fees", "scholarships"):
        routes = topic_links(soup, page, root, "admissions")
        if not routes:
            routes = [(a.get_text(strip=True), urljoin(page, a["href"])) for a in soup.select("a[href]")
                      if urlsplit(urljoin(page, a["href"])).netloc == "college." + root]
        if routes and allowed(routes[0][1], root):
            try:
                page, body = fetch(routes[0][1], root)
                soup = BeautifulSoup(body, "html.parser")
                links = topic_links(soup, page, root, topic)
            except (urllib3.exceptions.HTTPError, OSError, ValueError):
                pass
    if links and not deep_link:
        try:
            page, body = fetch(links[0][1], root)
            soup = BeautifulSoup(body, "html.parser")
        except (urllib3.exceptions.HTTPError, OSError, ValueError):
            pass
    for tag in soup.select("nav, header, footer, script, style, noscript, [role=navigation]"):
        tag.decompose()
    main = soup.select_one("main, [role=main]") or soup.body
    if not main:
        raise ValueError("Empty page")
    excerpt = page_text(main)
    if not excerpt:
        raise ValueError("Empty page")
    articles = {}
    news_points = []
    if topic == "news":
        for heading in main.select("h2, h3, h4, article h1"):
            anchor = heading.find("a", href=True) or heading.find_parent("a", href=True)
            if not anchor:
                continue
            target = urljoin(page, anchor["href"])
            title = " ".join(heading.stripped_strings)
            if len(title.split()) < 4 or not allowed(target, root) or target in articles:
                continue
            card = heading.find_parent("article") or heading.parent
            date = card.find("time")
            stamp = (date.get("datetime") or date.get_text(strip=True)) if date else ""
            articles[target] = f"{stamp[:10]} · {title}" if stamp else title
            lead = card.find("p") if len(card.select("h2, h3, h4")) <= 1 else None
            details = key_points(lead.get_text(" ", strip=True)) if lead else []
            news_points.append(details[0] if details else articles[target])
            if len(articles) == 3:
                break
    title = soup.title.get_text(" ", strip=True) if soup.title else "University website"
    sources = [(title, page)] + [(label, u) for u, label in articles.items()]
    for label, target in links[:3]:
        if target not in {u for _, u in sources}:
            sources.append((label, target))
    # Surface one short, source-attributed passage for students using keyless mode.
    passage = ""
    if topic != "news":
        for p in main.select("p, li"):
            paragraph = " ".join(p.stripped_strings)
            for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
                terms = [t for t in WORDS[topic] if t != "apply"] + (["apply for", "apply to"] if topic == "admissions" else [])
                if 6 <= len(sentence.split()) <= 24 and any(term in sentence.casefold() for term in terms):
                    passage = sentence
                    break
            if passage:
                break
    return excerpt, sources, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), news_points, passage

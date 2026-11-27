"""Resolve university names to published websites using Hipo's directory and ROR."""
import gzip
import json
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import requests
import streamlit as st


def normalize(text):
    decomposed = unicodedata.normalize("NFKD", text.casefold().replace("&", " and "))
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in decomposed if not unicodedata.combining(c))))


def school_record(name, country, url):
    return {"name": name, "country": country, "url": url}


CURATED = {
    "LUMS": school_record("LUMS", "Pakistan", "https://lums.edu.pk/"),
    "NUST": school_record("NUST", "Pakistan", "https://nust.edu.pk/"),
    "FAST": school_record("FAST", "Pakistan", "https://www.nu.edu.pk/"),
}
ALIASES = {
    "LUMS": ("Lahore University of Management Sciences",),
    "FAST": ("NUCES", "FAST NUCES", "National University of Computer and Emerging Sciences"),
    "NUST": ("National University of Sciences and Technology",),
}


@lru_cache(maxsize=1)
def directory():
    path = Path(__file__).with_name("assets") / "universities.json.gz"
    with gzip.open(path, "rt", encoding="utf-8") as file:
        rows = json.load(file)
    names, short, informal = defaultdict(dict), defaultdict(dict), set()
    special = {urlsplit(s["url"]).hostname.removeprefix("www."): s for s in CURATED.values()}
    for name, country, url, domain in rows:
        host = urlsplit(url).hostname.removeprefix("www.")
        record = special.get(host, dict(school_record(name, country, url), domain=domain))
        key = record["url"]
        full = normalize(name)
        names[full][key] = record
        short[normalize(host)][key] = record
        short[normalize(domain)][key] = record
        stem = re.sub(r"^university of | university$", "", full)
        if stem != full and len(stem) >= 3:
            short[stem][key] = record
            if len(stem) >= 4 and stem not in {"college", "national", "technology", "international", "science", "education", "state", "city", "union", "central", "western", "eastern", "open", "commerce", "arts", "management", "engineering", "business", "health"}:
                informal.add(stem)
        prefix = domain.split(".")[0]
        if len(prefix) >= 2 and prefix.isalnum():
            short[prefix][key] = record
    for code, aliases in ALIASES.items():
        for alias in (code, *aliases):
            record = CURATED[code]
            names[normalize(alias)][record["url"]] = record
    return names, short, informal


@st.cache_data(ttl=86400, max_entries=512, show_spinner=False)
def registry_search(term):
    response = requests.get("https://api.ror.org/v2/organizations",
                            params={"query": term, "filter": "types:education"}, timeout=(3, 6))
    response.raise_for_status()
    results, exact = [], []
    for item in response.json().get("items", [])[:8]:
        name = next((n["value"] for n in item["names"] if "ror_display" in n["types"]), "")
        url = next((v["value"] for v in item.get("links", []) if v["type"] == "website"), "")
        parsed = urlsplit(url)
        if not name or parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username:
            continue
        country = next((p["geonames_details"]["country_name"] for p in item.get("locations", [])), "")
        aliases = [normalize(n["value"]) for n in item["names"]]
        words = set(normalize(term).split()) - {"of", "the", "university", "at", "in", "and"}
        if words and any(words <= set((a + " " + normalize(country)).split()) for a in aliases):
            record = school_record(name, country, parsed._replace(scheme="https").geturl())
            results.append(record)
            if normalize(term) in aliases:
                exact.append(record)
    return (exact or results)[:5]


def name_fragment(question, has_context):
    text = question.strip(" ?.!,\n")
    matches = list(re.finditer(r"\b(?:at|about|for|from|to)\s+", text, re.I))
    match = matches[-1] if matches else None
    # Keep 'University of X' intact when stripping the question.
    if match and not re.search(r"\b(?:university|institute|college)\s*$", text[:match.start()], re.I):
        text = text[match.end():]
    text = re.split(r"\s+(?:admissions?|fees?|tuition|scholarships?|headlines?|news|contacts?|deadlines?)\b", text, maxsplit=1, flags=re.I)[0]
    if (re.match(r"^(what|how|where|when|which|are|can|is|do|tell|show|please|i|my)\b", text, re.I)
            or normalize(text) in {"it", "there", "me", "this", "that", "this university", "the university", "the deadline",
                                   "admissions", "fees", "scholarships", "latest", "news", "more", "thanks", "hello", "hi"}
            or len(text.split()) > 14):
        return ""
    if has_context and not match and not (text.isupper() or re.search(r"\b(university|college|institute|polytechnic)\b", text, re.I)):
        return ""
    return text.strip()


def resolve(question, previous):
    names, short, informal = directory()
    urls = re.findall(r"https?://[^\s<>]+", question, re.I)
    if urls:
        try:
            site = urlsplit(urls[0].rstrip(").,;"))
            host = (site.hostname or "").encode("idna").decode("ascii")
            if (site.scheme.lower() != "https" or site.username or site.password or site.port not in (None, 443)
                    or not re.fullmatch(r"(?:[a-z0-9-]+\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]+)", host)):
                return [], True
            known = short.get(normalize(host.removeprefix("www.")), {})
            record = next(iter(known.values())) if len(known) == 1 else school_record(host, "", "")
            return [dict(record, url=site._replace(netloc=host, query="", fragment="").geturl(), supplied=True)], True
        except (ValueError, UnicodeError):
            return [], True
    choices = previous.get("choices", [])
    normalized = normalize(question)
    if choices:
        if normalized.isdigit() and 1 <= int(normalized) <= len(choices):
            return [choices[int(normalized) - 1]], True
        selected = [c for c in choices if normalized in (normalize(c["country"]), normalize(c["name"]))]
        if selected:
            return selected, True

    words = normalized.split()
    matches = {}
    pos = 0
    while pos < len(words):
        for length in range(min(23, len(words) - pos), 0, -1):
            phrase = " ".join(words[pos:pos+length])
            if phrase in names:
                matches.update(names[phrase])
                pos += length
                break
        else:
            pos += 1
    fragment = name_fragment(question, bool(previous.get("institution")))
    if not matches:
        country_aliases = {"uk": "united kingdom", "usa": "united states", "us": "united states"}
        term, _, country = fragment.partition(",")
        country = country_aliases.get(normalize(country), normalize(country))
        for term in (normalize(term), normalized):
            if term in short and term not in {"university", "college", "institute", "it", "me", "hi", "us", "the"}:
                matches.update({k: v for k, v in short[term].items() if not country or normalize(v["country"]) == country})
                break
    if not matches and not re.search(r"\b(university|college|institute)\b", normalized):
        acronyms = {normalize(a) for a in re.findall(r"\b[A-Z]{2,8}\b", question)} - {"us", "uk", "ai", "bs", "ms", "phd", "cs"}
        for size in range(min(6, len(words)), 0, -1):
            for start in range(len(words) - size + 1):
                term = " ".join(words[start:start + size])
                if term in informal or term in acronyms:
                    matches.update(short.get(term, {}))
            if matches:
                break
    if matches:
        localized = [r for r in matches.values() if f" {normalize(r['country'])} " in f" {normalized} "]
        return (localized or list(matches.values()))[:5], True
    if previous.get("institution") and re.search(
        r"\b(student|students|applicants?|process|application|requirements?|cost|deadline|tuition|fees?|documents?|campus|programmes?|programs?|scholarships?|financial aid)\b",
        question, re.I
    ) and not re.search(r"\b(university|college|institute|at|from)\b", fragment, re.I) and not re.search(r"\b(?:at|from)\s", question, re.I):
        return [], False
    if fragment and normalize(fragment) not in {"tuition", "tuition fees", "the fees", "financial aid", "admission", "deadlines", "the cost", "the application process"}:
        try:
            return registry_search(fragment), True
        except (requests.RequestException, ValueError):
            return [], True
    return [], False

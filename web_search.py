"""AURA web research helpers using DuckDuckGo search and safe webpage extraction."""
from __future__ import annotations
import ipaddress
import socket
from urllib.parse import urlparse, urljoin
import requests

USER_AGENT = "AURA-PersonalAssistant/1.0 (web research)"
MAX_PAGE_BYTES = 3 * 1024 * 1024
TIMEOUT = 12


def _format_results(rows, limit=6):
    output=[]
    for i,item in enumerate(list(rows or [])[:limit],1):
        title=item.get('title') or item.get('heading') or 'Untitled'
        url=item.get('href') or item.get('url') or ''
        body=item.get('body') or item.get('description') or item.get('snippet') or ''
        output.append(f"{i}. {title}\n{body}\nSource: {url}")
    return '\n\n'.join(output) if output else 'No search results were returned.'


def search_web(query, max_results=6, timelimit=None):
    query=str(query or '').strip()
    if not query: return 'Please provide a search query.'
    try:
        from ddgs import DDGS
        with DDGS(timeout=TIMEOUT) as ddgs:
            rows=ddgs.text(query, max_results=max(1,min(int(max_results),10)), timelimit=timelimit)
            return _format_results(rows,max_results)
    except Exception as exc:
        return f"Web search failed: {type(exc).__name__}: {exc}"


def search_news(query, max_results=6):
    query=str(query or '').strip()
    if not query: return 'Please provide a news search query.'
    try:
        from ddgs import DDGS
        with DDGS(timeout=TIMEOUT) as ddgs:
            rows=ddgs.news(query,max_results=max(1,min(int(max_results),10)))
            return _format_results(rows,max_results)
    except Exception as exc:
        return f"News search failed: {type(exc).__name__}: {exc}"


def search_images(query, max_results=5):
    query=str(query or '').strip()
    if not query: return 'Please provide an image search query.'
    try:
        from ddgs import DDGS
        with DDGS(timeout=TIMEOUT) as ddgs:
            rows=ddgs.images(query,max_results=max(1,min(int(max_results),8)))
            output=[]
            for i,item in enumerate(list(rows or [])[:max_results],1):
                output.append(f"{i}. {item.get('title','Image')}\nImage: {item.get('image','')}\nPage: {item.get('url','')}")
            return '\n\n'.join(output) or 'No images found.'
    except Exception as exc:
        return f"Image search failed: {type(exc).__name__}: {exc}"


def search_videos(query, max_results=5):
    query=str(query or '').strip()
    if not query: return 'Please provide a video search query.'
    try:
        from ddgs import DDGS
        with DDGS(timeout=TIMEOUT) as ddgs:
            rows=ddgs.videos(query,max_results=max(1,min(int(max_results),8)))
            return _format_results(rows,max_results)
    except Exception as exc:
        return f"Video search failed: {type(exc).__name__}: {exc}"


def _validate_public_url(url):
    parsed=urlparse(str(url or '').strip())
    if parsed.scheme not in ('http','https') or not parsed.hostname:
        raise ValueError('Only public HTTP and HTTPS webpages are supported.')
    host=parsed.hostname
    if host.lower() in ('localhost','localhost.localdomain'):
        raise ValueError('Localhost URLs are blocked.')
    try:
        addresses=socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme=='https' else 80), type=socket.SOCK_STREAM)
    except Exception as exc:
        raise ValueError(f'Could not resolve webpage host: {exc}')
    for entry in addresses:
        ip=ipaddress.ip_address(entry[4][0])
        if not ip.is_global:
            raise ValueError('Private, local, and non-public network addresses are blocked.')
    return url


def read_webpage(url):
    current=str(url or '').strip()
    headers={'User-Agent':USER_AGENT,'Accept':'text/html, text/plain;q=0.9'}
    try:
        for _ in range(5):
            _validate_public_url(current)
            response=requests.get(current,headers=headers,timeout=TIMEOUT,stream=True,allow_redirects=False)
            if response.is_redirect or response.is_permanent_redirect:
                location=response.headers.get('Location')
                response.close()
                if not location: return 'Webpage redirect had no destination.'
                current=urljoin(current,location)
                continue
            response.raise_for_status()
            content_type=response.headers.get('Content-Type','').lower()
            if not any(kind in content_type for kind in ('text/html','text/plain','application/xhtml')):
                response.close()
                return f'Unsupported webpage content type: {content_type or "unknown"}'
            chunks=[]; size=0
            for chunk in response.iter_content(65536):
                if not chunk: continue
                size+=len(chunk)
                if size>MAX_PAGE_BYTES:
                    response.close(); return 'Webpage is larger than the 3 MB reading limit.'
                chunks.append(chunk)
            response.close()
            raw=b''.join(chunks)
            import trafilatura
            text=trafilatura.extract(raw.decode(response.encoding or 'utf-8',errors='replace'),include_links=True,include_tables=True)
            if not text: return 'The webpage opened, but no readable article text was extracted.'
            return f"Source: {current}\n\n{text[:18000]}"
        return 'Too many webpage redirects.'
    except Exception as exc:
        return f"Could not read webpage: {type(exc).__name__}: {exc}"


def deep_research(topic):
    topic=str(topic or '').strip()
    if not topic: return 'Please provide a research topic.'
    queries=[topic,topic+' latest developments',topic+' expert analysis',topic+' risks and limitations']
    sections=[]
    for query in queries:
        sections.append(f"SEARCH: {query}\n{search_web(query,5)}")
    return '\n\n'+'\n\n'.join(sections)

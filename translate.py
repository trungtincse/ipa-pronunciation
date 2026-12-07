"""English -> Vietnamese translation via Google Translate (network call).

By default uses the free web endpoint (translate.googleapis.com, client=gtx),
which needs no key but is unofficial and may be rate-limited. If the
GOOGLE_TRANSLATE_API_KEY environment variable is set, the official
Cloud Translation API v2 is used instead.
"""

import html
import os
import ssl

import httpx

_API_KEY = os.environ.get("GOOGLE_TRANSLATE_API_KEY", "").strip()
# Use the OS trust store (not certifi) so corporate TLS-inspection CAs work.
_client = httpx.Client(timeout=10.0, verify=ssl.create_default_context())


def _translate_free(text: str) -> str:
    r = _client.get(
        "https://translate.googleapis.com/translate_a/single",
        params={"client": "gtx", "sl": "en", "tl": "vi", "dt": "t", "q": text},
    )
    r.raise_for_status()
    # response: [[["translated chunk", "source chunk", ...], ...], ...]
    return "".join(part[0] for part in r.json()[0] if part and part[0])


def _translate_official(texts: list[str]) -> list[str]:
    r = _client.post(
        "https://translation.googleapis.com/language/translate/v2",
        params={"key": _API_KEY},
        json={"q": texts, "source": "en", "target": "vi", "format": "text"},
    )
    r.raise_for_status()
    return [html.unescape(t["translatedText"]) for t in r.json()["data"]["translations"]]


def translate(texts: list[str]) -> list[str]:
    result = [""] * len(texts)
    idx = [i for i, t in enumerate(texts) if t.strip()]
    if not idx:
        return result
    if _API_KEY:
        out = _translate_official([texts[i].strip() for i in idx])
    else:
        out = [_translate_free(texts[i].strip()) for i in idx]
    for i, t in zip(idx, out):
        result[i] = t.strip()
    return result

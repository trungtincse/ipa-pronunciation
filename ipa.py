"""Convert Kokoro/misaki US-English phonemes to dictionary-style transcriptions.

misaki (Kokoro's G2P) uses a compact alphabet where every phoneme is a single
character ("A" = eɪ, "ʤ" = dʒ, "T" = flap t, "ɹ" = r) and puts stress marks
right before the stressed *vowel*. Dictionaries put stress marks before the
stressed *syllable*, so each word is first split into syllables, then rendered
in one of two styles:

Cambridge Dictionary (US IPA)   misaki_to_ipa()
  /ˈwɑː.t̬ɚ/  "." between syllables, r e t̬ ɚ ɝː, long vowels iː uː ɑː ɔː,
  ɔ merged into ɑː except before r, no stress mark on one-syllable words.

Merriam-Webster respelling      misaki_to_mw()
  \\ˈwȯ-tər\\  "-" between syllables, ā ē ī ō ü ä ȯ u̇ au̇ ȯi, ə for both
  schwa and the "cut" vowel, ch j sh zh th t͟h y, ᵊ for syllabic l/n.
"""

import re

VOWELS = set("AIOWYaeiouæɑɒɔəɛɜɪʊʌᵊᵻɐɚɝ")
LAX = set("ɪɛæʌʊ")  # short vowels that keep a following consonant when stressed
STRESS = set("ˈˌ")

_SINGLE = set("pbtdkɡgfvθðszʃʒhʧʤmnlɹwjɾʔT")
_CLUSTERS = {
    "pl", "pɹ", "bl", "bɹ", "tɹ", "dɹ", "kl", "kɹ", "ɡl", "ɡɹ", "gl", "gɹ",
    "fl", "fɹ", "θɹ", "ʃɹ", "sp", "st", "sk", "sm", "sn", "sl", "sw", "sf",
    "tw", "dw", "kw", "ɡw", "gw", "θw",
    "pj", "bj", "kj", "ɡj", "gj", "fj", "vj", "mj", "hj",
    "spl", "spɹ", "stɹ", "skɹ", "skw", "spj", "skj",
}

# word-final syllabic n/l after an obstruent (button "bˈʌtn" -> "bˈʌtᵊn")
_SYLLABIC = re.compile(r"([pbtdkɡgfvθðszʃʒʧʤT])([nl])$")
# ᵊ right after a vowel is a plain schwa, not a syllabic consonant
_VOWEL_SCHWA = re.compile("([" + "".join(sorted(VOWELS)) + "][ˈˌ]?)ᵊ")


def _is_onset(cluster: str) -> bool:
    return not cluster or (len(cluster) == 1 and cluster in _SINGLE) or cluster in _CLUSTERS


class _Word:
    """A misaki word split into phones, nuclei and syllables."""

    def __init__(self, word: str, keep_lax_coda: bool):
        word = _SYLLABIC.sub(r"\1ᵊ\2", word)
        self.phones: list[str] = []
        self.nuclei: list[tuple[int, str]] = []  # (phone index, stress mark)
        pending = ""
        for ch in word:
            if ch in STRESS:
                pending = ch
                continue
            self.phones.append(ch)
            if ch in VOWELS:
                self.nuclei.append((len(self.phones) - 1, pending))
                pending = ""

        p, n = self.phones, len(self.phones)
        # ə/ɜ + ɹ not followed by a vowel = one r-coloured vowel; the ɹ is absorbed
        self.absorbed = {
            i + 1 for i, _ in self.nuclei
            if p[i] in "ɜə" and i + 1 < n and p[i + 1] == "ɹ"
            and (i + 2 >= n or p[i + 2] not in VOWELS)
        }

        # syllable starts: maximal onset, except a post-vocalic r after a stressed
        # vowel stays in the coda (very /ˈver.i/), and for Cambridge a stressed lax
        # vowel keeps one consonant (better /ˈbet̬.ɚ/)
        starts = [0]
        for (a, a_stress), (b, _) in zip(self.nuclei, self.nuclei[1:]):
            lo = a + 1 + (1 if a + 1 in self.absorbed else 0)
            run = "".join(p[lo:b])
            k = next(k for k in range(len(run), -1, -1) if _is_onset(run[len(run) - k:]))
            if a_stress and run and k == len(run):
                if run[0] == "ɹ" or (keep_lax_coda and p[a] in LAX):
                    k -= 1
            starts.append(b - k)
        ends = starts[1:] + [n]
        self.syllables = [
            (stress, idx, range(s, e)) for s, e, (idx, stress) in zip(starts, ends, self.nuclei)
        ]

    def render(self, vowel, consonant, sep: str, mono_stress: bool, sep_before_stress: bool) -> str:
        p, n = self.phones, len(self.phones)
        mono = len(self.syllables) == 1
        out = []
        for s, (stress, idx, rng) in enumerate(self.syllables):
            if mono:
                out.append("ˈ" if stress and mono_stress else "")
            else:
                lead = sep if s > 0 and (sep_before_stress or not stress) else ""
                out.append(lead + stress)
            for i in rng:
                if i in self.absorbed:
                    continue
                if i == idx:
                    nxt = p[i + 1] if i + 1 < n else ""
                    out.append(vowel(p[i], i + 1 in self.absorbed, nxt, bool(stress), mono))
                else:
                    out.append(consonant(p[i]))
        return "".join(out)


# ---------------------------------------------------------------- Cambridge
_CAM_CONS = {"ʤ": "dʒ", "ʧ": "tʃ", "ɹ": "r", "T": "t̬", "ɾ": "t̬", "g": "ɡ"}
_CAM_VOWEL = {
    "A": "eɪ", "I": "aɪ", "O": "oʊ", "W": "aʊ", "Y": "ɔɪ",
    "ᵊ": "ə", "ᵻ": "ɪ", "ɐ": "ə", "ɛ": "e", "ɒ": "ɑː", "ɑ": "ɑː",
}


def _cam_vowel(sym, r_coloured, nxt, stressed, mono):
    if r_coloured:
        return "ɝː" if stressed or sym == "ɜ" else "ɚ"
    if sym == "ɔ":
        return "ɔː" if nxt == "ɹ" else "ɑː"
    if sym in "iu":
        return sym + "ː" if stressed or mono else sym
    return _CAM_VOWEL.get(sym, sym)


# ----------------------------------------------------------- Merriam-Webster
_MW_CONS = {
    "ʤ": "j", "ʧ": "ch", "ʃ": "sh", "ʒ": "zh", "θ": "th", "ð": "t͟h",
    "j": "y", "ɹ": "r", "T": "t", "ɾ": "t", "ɡ": "g", "ʔ": "t",
}
_MW_VOWEL = {
    "A": "ā", "I": "ī", "O": "ō", "W": "au̇", "Y": "ȯi",
    "æ": "a", "ɑ": "ä", "ɒ": "ä", "ɔ": "ȯ", "ɛ": "e", "e": "e", "ɪ": "i",
    "i": "ē", "u": "ü", "ʊ": "u̇", "ʌ": "ə", "ə": "ə", "ɐ": "ə", "ᵻ": "ə", "ɜ": "ər",
}


def _mw_vowel(sym, r_coloured, nxt, stressed, mono):
    if r_coloured:
        return "ər"
    if sym == "ᵊ":
        return "ᵊ" if nxt in ("n", "l", "m") else "ə"
    return _MW_VOWEL.get(sym, sym)


# ------------------------------------------------------------------- public
def _convert(phonemes: str, style: str) -> str:
    words = []
    for w in phonemes.split(" "):
        if not any(c in VOWELS for c in w):
            cons = _CAM_CONS if style == "cam" else _MW_CONS
            words.append("".join(cons.get(c, c) for c in w if c not in STRESS))
        elif style == "cam":
            words.append(_Word(w, True).render(_cam_vowel, lambda c: _CAM_CONS.get(c, c), ".", False, False))
        else:
            w = _VOWEL_SCHWA.sub(r"\1ə", w)
            words.append(_Word(w, False).render(_mw_vowel, lambda c: _MW_CONS.get(c, c), "-", True, True))
    return " ".join(words)


def misaki_to_ipa(phonemes: str) -> str:
    """misaki phonemes -> Cambridge Dictionary US IPA (without the slashes)."""
    return _convert(phonemes, "cam")


def misaki_to_mw(phonemes: str) -> str:
    """misaki phonemes -> Merriam-Webster respelling (without the backslashes)."""
    return _convert(phonemes, "mw")


if __name__ == "__main__":
    # misaki input -> (Cambridge US, Merriam-Webster)
    cases = {
        "wˈɔTəɹ": ("ˈwɑː.t̬ɚ", "ˈwȯ-tər"),                      # water
        "bˈɛTəɹ": ("ˈbet̬.ɚ", "ˈbe-tər"),                       # better
        "bˈɜɹd": ("bɝːd", "ˈbərd"),                            # bird
        "dˈɔɡ": ("dɑːɡ", "ˈdȯg"),                              # dog
        "fˈɑks": ("fɑːks", "ˈfäks"),                           # fox
        "ˈOvəɹ": ("ˈoʊ.vɚ", "ˈō-vər"),                         # over
        "lˈAzi": ("ˈleɪ.zi", "ˈlā-zē"),                        # lazy
        "sˈɪTi": ("ˈsɪt̬.i", "ˈsi-tē"),                         # city
        "lˈɪTᵊl": ("ˈlɪt̬.əl", "ˈli-tᵊl"),                      # little
        "bˈʌtn": ("ˈbʌt.ən", "ˈbə-tᵊn"),                       # button
        "fˈɑðəɹ": ("ˈfɑː.ðɚ", "ˈfä-t͟hər"),                     # father
        "kˈɑɹ": ("kɑːr", "ˈkär"),                              # car
        "vˈɛɹi": ("ˈver.i", "ˈver-ē"),                         # very
        "kˈɑmə": ("ˈkɑː.mə", "ˈkä-mə"),                        # comma
        "əbˈWt": ("əˈbaʊt", "ə-ˈbau̇t"),                        # about
        "pɹənˌʌnsiˈAʃən": ("prəˌnʌn.siˈeɪ.ʃən", "prə-ˌnən-sē-ˈā-shən"),  # pronunciation
        "ɪmpˈɔɹtᵊnt": ("ɪmˈpɔːr.tənt", "im-ˈpȯr-tᵊnt"),        # important
        "nˈʌθɪŋ": ("ˈnʌθ.ɪŋ", "ˈnə-thiŋ"),                     # nothing
        "ʤˈʌmps": ("dʒʌmps", "ˈjəmps"),                        # jumps
        "jˈʊɹ": ("jʊr", "ˈyu̇r"),                               # your
        "ðə": ("ðə", "t͟hə"),                                   # the
        "sˈi": ("siː", "ˈsē"),                                 # see
        "ɹˈiᵊli": ("ˈriː.ə.li", "ˈrē-ə-lē"),                   # really
    }
    bad = 0
    for src, (cam, mw) in cases.items():
        got = (misaki_to_ipa(src), misaki_to_mw(src))
        ok = got == (cam, mw)
        bad += not ok
        line = f"{'OK ' if ok else 'BAD'} {src:16} /{got[0]}/  \\{got[1]}\\"
        print(line if ok else f"{line}   expected /{cam}/ \\{mw}\\")
    raise SystemExit(bad)

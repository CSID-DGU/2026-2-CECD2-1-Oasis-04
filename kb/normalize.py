"""정류장·역 이름 정규화, 별칭 생성, 한글 자모 분해.

- normalize_name: 검색 키용 표준형 (공백·괄호·특수문자 제거)
- make_aliases: 사람들이 실제로 부르는 변형들 (역 접미사, 괄호 제거, 점으로 이어진 이름 분리, 약칭)
- to_jamo: "선릉역" → "ㅅㅓㄴㄹㅡㅇㅇㅕㄱ" (편집거리 비교용. 받침 하나 차이도 가깝게 잡힌다)
- pron_variants / pron_keys: 소리 나는 대로 읽은 꼴과 그 소리 키 ("학여울" → 하겨울 / 항녀울)
"""
import re
import unicodedata

from jamo import h2j, j2hcj

_PAREN = re.compile(r"[\(\[（【][^\)\]）】]*[\)\]）】]")
_NONWORD = re.compile(r"[^0-9A-Za-z가-힣]")
_SPLIT = re.compile(r"[.·/,]")
# 괄호 안에 있어도 장소 이름이 아닌 것: 노선('1호선', '경의선'), 구분('지하'), 숫자
_NOT_A_NAME = re.compile(r"(호선|선$|^지하$|^지상$|급행|미정차|공항철도|^[0-9]+$)")
# 음성 인식은 "종로삼가", "사호선" 처럼 한글 숫자로 적는 경우가 많다 → 표기를 숫자로 통일 (종로3가, 4호선)
_NUM = {"일": "1", "이": "2", "삼": "3", "사": "4", "오": "5", "육": "6", "칠": "7", "팔": "8", "구": "9", "십": "10"}
_KNUM = re.compile(r"(십[일이삼사오육칠팔구]|[일이삼사오육칠팔구]십[일이삼사오육칠팔구]?|[일이삼사오육칠팔구십])"
                   r"(?=(가|호선|번|동|리)(역|정류장|$|[^가-힣]))")


def _knum_to_digits(m: re.Match) -> str:
    s = m.group(1)
    if len(s) == 1:
        return _NUM[s]
    if s.startswith("십"):
        return str(10 + int(_NUM[s[1]]))
    tens = int(_NUM[s[0]]) * 10
    return str(tens + (int(_NUM[s[2]]) if len(s) == 3 else 0))

# 긴 이름 → 흔히 쓰는 약칭 (왼쪽이 포함되면 오른쪽으로 바꾼 별칭도 만든다)
_ABBREV = [
    ("대학교병원", "대병원"),
    ("대학교", "대"),
    ("초등학교", "초교"),
    ("초등학교", "초"),
    ("중학교", "중"),
    ("고등학교", "고"),
    ("주민센터", "동사무소"),
    ("사거리", "네거리"),
    ("아파트", "아파트앞"),
    ("버스터미널", "터미널"),
    ("종합운동장", "운동장"),
]


def normalize_name(name: str) -> str:
    s = unicodedata.normalize("NFC", name or "").strip()
    s = _PAREN.sub("", s)
    s = _NONWORD.sub("", s)
    s = _KNUM.sub(_knum_to_digits, s)
    return s


def to_jamo(name: str) -> str:
    return j2hcj(h2j(normalize_name(name)))


# 음성 인식 오류에서 자주 섞이는 소리끼리 같은 기호로 묶는다 (받침 비음 ㄴ/ㅇ/ㅁ, 모음 ㅐ/ㅔ, 격음·경음 등)
_PHON_MAP = str.maketrans({
    "ㅐ": "ㅔ", "ㅒ": "ㅖ", "ㅙ": "ㅞ", "ㅚ": "ㅞ", "ㅢ": "ㅣ",
    "ㄲ": "ㄱ", "ㅋ": "ㄱ", "ㄸ": "ㄷ", "ㅌ": "ㄷ", "ㅃ": "ㅂ", "ㅍ": "ㅂ", "ㅆ": "ㅅ", "ㅉ": "ㅈ", "ㅊ": "ㅈ",
    "ㅇ": "ㄴ", "ㅁ": "ㄴ",   # 받침 비음 (초성 ㅇ은 소리값이 없으므로 아래에서 따로 지움)
})


def to_phonetic(name: str) -> str:
    """소리 기준 근사 키. 초성 ㅇ(무음)은 지우고, 비슷한 소리는 한 기호로 합친다.
    예) 선능력 → ㅅㅓㄴㄴㅡㄴㄹㅕㄱ, 선릉역 → ㅅㅓㄴㄹㅡㄴㅕㄱ (편집거리가 자모보다 가까워진다)"""
    return _phon(normalize_name(name))


def _phon(s: str) -> str:
    out = []
    for ch in s:
        if "가" <= ch <= "힣":
            code = ord(ch) - 0xAC00
            cho, jung, jong = code // 588, (code % 588) // 28, code % 28
            parts = []
            if cho != 11:  # ㅇ 초성은 무음
                parts.append("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"[cho])
            parts.append("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"[jung])
            if jong:
                parts.append(" ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"[jong][-1])
            out.append("".join(parts))
        else:
            out.append(ch)
    return "".join(out).translate(_PHON_MAP)


# ---------------------------------------------------------------- 표준 발음 (소리 나는 대로)
# 이름을 소리 나는 대로 바꾼 꼴: 선릉 → 설릉, 왕십리 → 왕심니, 학여울 → 하겨울 / 항녀울.
# 사람마다 다르게 읽는 자리(ㄴ 첨가, ㄴ+ㄹ, ㅎ 약화)는 여러 꼴을 모두 만든다. 된소리는 소리 키에서 예사소리와 같아 따로 다루지 않는다.
_CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_JONG = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ",
         "ㅁ", "ㅂ", "ㅄ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
# 자음 앞·말끝의 받침 대표음
_REP = {"ㄲ": "ㄱ", "ㅋ": "ㄱ", "ㄳ": "ㄱ", "ㄺ": "ㄱ", "ㅅ": "ㄷ", "ㅆ": "ㄷ", "ㅈ": "ㄷ", "ㅊ": "ㄷ", "ㅌ": "ㄷ", "ㅎ": "ㄷ",
        "ㅍ": "ㅂ", "ㄿ": "ㅂ", "ㅄ": "ㅂ", "ㄵ": "ㄴ", "ㄶ": "ㄴ", "ㄼ": "ㄹ", "ㄽ": "ㄹ", "ㄾ": "ㄹ", "ㅀ": "ㄹ", "ㄻ": "ㅁ"}
# 겹받침이 모음 앞에서 나뉘는 꼴 (앞은 남고 뒤가 다음 글자로 넘어간다)
_SPLIT_JONG = {"ㄳ": ("ㄱ", "ㅆ"), "ㄵ": ("ㄴ", "ㅈ"), "ㄺ": ("ㄹ", "ㄱ"), "ㄻ": ("ㄹ", "ㅁ"), "ㄼ": ("ㄹ", "ㅂ"),
               "ㄽ": ("ㄹ", "ㅆ"), "ㄾ": ("ㄹ", "ㅌ"), "ㄿ": ("ㄹ", "ㅍ"), "ㅄ": ("ㅂ", "ㅆ")}
_NASAL = {"ㄱ": "ㅇ", "ㄷ": "ㄴ", "ㅂ": "ㅁ"}
_ASPIRATE = {"ㄱ": "ㅋ", "ㄷ": "ㅌ", "ㅂ": "ㅍ", "ㅈ": "ㅊ"}
_TENSE = {"ㄱ": "ㄲ", "ㄷ": "ㄸ", "ㅂ": "ㅃ", "ㅅ": "ㅆ", "ㅈ": "ㅉ"}
_N_INSERT_VOWELS = set("ㅣㅑㅕㅛㅠ")     # 이·야·여·요·유 앞에서 ㄴ이 덧나기도 한다 (서울역→서울력, 시청역→시청녁)


def _uniq(items):
    return list(dict.fromkeys(items))


def _before_consonant(j, c, v):
    """받침 j 뒤에 자음 c(뒤 모음 v)가 올 때 소리 나는 (받침, 초성) 후보들. 첫째가 표준 발음."""
    if j in ("ㅎ", "ㄶ", "ㅀ"):
        rest = {"ㅎ": "", "ㄶ": "ㄴ", "ㅀ": "ㄹ"}[j]
        if c in _ASPIRATE:
            return [(rest, _ASPIRATE[c])]               # 놓고→노코, 많다→만타 (거센소리)
        if c == "ㅅ":
            return [(rest, "ㅆ")]
        if c == "ㄴ":
            return [("ㄹ", "ㄹ")] if j == "ㅀ" else [("ㄴ", "ㄴ")]   # 뚫는→뚤른, 놓는→논는
        j = rest or "ㄷ"
    if c == "ㅎ":
        if j in _SPLIT_JONG and _SPLIT_JONG[j][1] in _ASPIRATE:
            first, second = _SPLIT_JONG[j]
            return [(first, _ASPIRATE[second])]         # 밝히다→발키다
        r = _REP.get(j, j)
        if r in _ASPIRATE:
            return [("", "ㅊ" if r == "ㄷ" and v == "ㅣ" else _ASPIRATE[r])]   # 입학→이팍, 백화점→배콰점, 굳히다→구치다
        if r in ("ㄴ", "ㄹ", "ㅁ", "ㅇ"):
            return [(r, "ㅎ"), ("ㅇ", "ㅇ") if r == "ㅇ" else ("", r)]       # 전화→[저놔]처럼 ㅎ이 약해지기도 한다
        return [(r, c)]
    r = _REP.get(j, j)
    if c == "ㄹ":
        if r == "ㄴ":
            return [("ㄹ", "ㄹ"), ("ㄴ", "ㄴ")]         # 선릉→설릉 (유음화), 생산량→생산냥 처럼 ㄴㄴ으로도 읽는다
        if r == "ㄹ":
            return [("ㄹ", "ㄹ")]
        if r in ("ㅁ", "ㅇ"):
            return [(r, "ㄴ")]                         # 정릉→정능, 종로→종노
        return [(_NASAL[r], "ㄴ")]                     # 독립문→동님문, 왕십리→왕심니
    if c in ("ㄴ", "ㅁ"):
        if r in _NASAL:
            return [(_NASAL[r], c)]                    # 학년→항년, 합니다→함니다
        return [("ㄹ", "ㄹ")] if r == "ㄹ" and c == "ㄴ" else [(r, c)]   # 설날→설랄
    if r in _NASAL and c in _TENSE:
        return [(r, _TENSE[c])]                        # 압구정→압꾸정
    return [(r, c)]


def _before_vowel(j, v, n_insert=True):
    """받침 j 뒤에 모음 v(초성 ㅇ)가 올 때 (받침, 초성) 후보들. 첫째가 받침이 넘어가는 표준 발음."""
    if j == "ㅇ":
        opts = [("ㅇ", "ㅇ")]
    elif j == "ㅎ":
        opts = [("", "ㅇ")]                            # 좋아→조아
    elif j in ("ㄶ", "ㅀ"):
        opts = [("", "ㄴ" if j == "ㄶ" else "ㄹ")]     # 많이→마니, 싫어→시러
    elif j in _SPLIT_JONG:
        opts = [_SPLIT_JONG[j]]                        # 읽어→일거
    elif j in ("ㄷ", "ㅌ") and v == "ㅣ":
        opts = [("", "ㅈ" if j == "ㄷ" else "ㅊ")]     # 굳이→구지, 같이→가치
    else:
        opts = [("", j)]                               # 학여울→하겨울 (받침이 넘어간다)
    if n_insert and v in _N_INSERT_VOWELS:
        opts += _before_consonant(j, "ㄴ", v)          # 학여울→항녀울, 서울역→서울력 (ㄴ 첨가)
    return _uniq(opts)


def _compose(cho, jung, jong):
    return chr(0xAC00 + (_CHO.index(cho) * 21 + _JUNG.index(jung)) * 28 + _JONG.index(jong))


_SINO = "영일이삼사오육칠팔구"


def _read_number(num: str) -> str:
    """숫자를 한자어로 읽은 글자: 3 → 삼, 10 → 십, 21 → 이십일. 세 자리 이상이나 0으로 시작하는 번호는 한 자씩 (419 → 사일구)"""
    if (len(num) > 1 and num.startswith("0")) or len(num) > 2:
        return "".join("공일이삼사오육칠팔구"[int(d)] for d in num)
    tens, ones = divmod(int(num), 10)
    if not tens:
        return _SINO[ones]
    return ("" if tens == 1 else _SINO[tens]) + "십" + (_SINO[ones] if ones else "")


def pron_variants(name: str, max_variants: int = 8, n_insert: bool = True) -> list[str]:
    """이름을 소리 나는 대로 적은 꼴들. 첫째가 표준 발음이고, 사람마다 갈리는 자리를 한두 곳 바꾼 꼴이 뒤따른다.
    숫자는 한자어로 읽어서 잇는다 (normalize_name 이 '왕십리' 를 '왕10리' 로 바꿔 두므로 '왕십리' 로 되읽어야 [왕심니] 가 된다).
    n_insert=False 면 이·야·여·요·유 앞에 ㄴ이 덧나는 꼴(항녀울, 서울력)은 만들지 않는다.
    예) 선릉역 → ['설릉역', '선능역', '설릉녁', '선능녁'],  학여울 → ['하겨울', '항녀울'],  왕십리 → ['왕심니']"""
    s = re.sub(r"[0-9]+", lambda m: _read_number(m.group(0)), normalize_name(name))
    syl = []   # 한글은 [초성, 중성, 종성], 영문은 글자 그대로
    for ch in s:
        if "가" <= ch <= "힣":
            code = ord(ch) - 0xAC00
            syl.append([_CHO[code // 588], _JUNG[(code % 588) // 28], _JONG[code % 28]])
        else:
            syl.append(ch)
    # 글자 사이마다 소리 후보를 구한다 (한 자리의 규칙은 앞 글자 받침과 뒤 글자 초성만 바꾸므로 자리끼리 독립이다)
    seams = []
    for i in range(len(syl) - 1):
        a, b = syl[i], syl[i + 1]
        if isinstance(a, list) and isinstance(b, list) and a[2]:
            opts = _before_vowel(a[2], b[1], n_insert) if b[0] == "ㅇ" else _before_consonant(a[2], b[0], b[1])
            seams.append((i, _uniq(opts)))
    # 표준 발음 → 한 자리만 다른 꼴 → 두 자리가 다른 꼴 순으로 max_variants 개까지
    multi = [k for k, (_, opts) in enumerate(seams) if len(opts) > 1]
    picks = [{}]
    picks += [{k: n} for k in multi for n in range(1, len(seams[k][1]))]
    picks += [{k1: n1, k2: n2} for x, k1 in enumerate(multi) for k2 in multi[x + 1:]
              for n1 in range(1, len(seams[k1][1])) for n2 in range(1, len(seams[k2][1]))]
    out = []
    for pick in picks:
        cur = [list(x) if isinstance(x, list) else x for x in syl]
        for k, (i, opts) in enumerate(seams):
            cur[i][2], cur[i + 1][0] = opts[pick.get(k, 0)]
        text = []
        for i, x in enumerate(cur):
            if not isinstance(x, list):
                text.append(x)
                continue
            cho, jung, jong = x
            nxt = cur[i + 1] if i + 1 < len(cur) else None
            if jong and not isinstance(nxt, list):
                jong = _REP.get(jong, jong)              # 말끝·숫자 앞 받침은 대표음 (밭→받)
            if jong in _SPLIT_JONG:                      # 자리 규칙이 다루지 않은 겹받침 (드묾)
                jong = _REP[jong]
            if jung == "ㅖ" and cho not in ("ㅇ", "ㄹ"):
                jung = "ㅔ"                              # 계→게, 혜→헤
            elif jung == "ㅕ" and cho in ("ㅈ", "ㅉ", "ㅊ"):
                jung = "ㅓ"                              # 져→저
            text.append(_compose(cho, jung, jong))
        out.append("".join(text))
        if len(_uniq(out)) >= max_variants:
            break
    return _uniq(out)


def pron_keys(name: str, n_insert: bool = True) -> list[str]:
    """소리 비교에 쓰는 키들: 적힌 그대로의 소리 키 + 소리 나는 대로 바꾼 꼴들의 소리 키 (중복 없이, 첫째가 적힌 그대로).
    n_insert 는 pron_variants 와 같다. 들은 말(질의) 쪽은 False 로 부른다:
    양쪽에 덧난 ㄴ을 넣으면 '…ㄴ녁' 끝이 겹쳐 엉뚱한 역끼리 가까워진다 (혜연역이 회현역보다 아현역에 붙음)."""
    return _uniq([to_phonetic(name)] + [_phon(v) for v in pron_variants(name, n_insert=n_insert)])


def paren_aliases(name: str, poi_type: str) -> set[str]:
    """지하철역 이름의 괄호 부기에서 나온 별칭: "성신여대입구(돈암)" → {"돈암", "돈암역"}. 노선·구분 표기는 뺀다.
    근처 시설이나 옛 이름이라 목적지 해석에는 쓰지만, 짧고 흔한 말이 많아 음성 보정의 유사 검색에는 넣지 않는다."""
    out = set()
    if poi_type != "SUBWAY_STATION":
        return out
    raw = unicodedata.normalize("NFC", name or "").strip()
    for inner in _PAREN.findall(raw):
        a = normalize_name(inner[1:-1])
        if len(a) >= 2 and not _NOT_A_NAME.search(a):
            out.add(a)
            out.add(a[:-1] if a.endswith("역") and len(a) > 2 else a + "역")
    return out


def make_aliases(name: str, poi_type: str) -> set[str]:
    """원래 이름을 제외한 별칭 집합. 모두 normalize_name 형태로 돌려준다."""
    out = set()
    raw = unicodedata.normalize("NFC", name or "").strip()
    base = normalize_name(raw)
    if not base:
        return out

    # 괄호 안 내용 (예: "서울역(1호선)" → "서울역", 괄호 안 "1호선"은 버림)
    no_paren = normalize_name(_PAREN.sub("", raw))
    if no_paren and no_paren != base:
        out.add(no_paren)

    # 점/가운뎃점/슬래시로 이어진 복합 이름 → 각 부분 (예: "○○아파트.○○초교")
    for part in _SPLIT.split(_PAREN.sub("", raw)):
        p = normalize_name(part)
        if p and p != base and len(p) >= 2:
            out.add(p)

    # 역 접미사: 지하철역은 "선릉" ↔ "선릉역" 둘 다, 버스정류장 "선릉역" → "선릉"
    cands = {base} | set(out)
    for c in list(cands):
        if c.endswith("역") and len(c) > 2:
            out.add(c[:-1])
        elif poi_type == "SUBWAY_STATION":
            out.add(c + "역")
    # 버스정류장 흔한 접미사 제거형: "○○앞", "○○입구", "○○정류장"
    for c in list(cands):
        for suf in ("정류장", "정류소", "입구", "앞"):
            if c.endswith(suf) and len(c) > len(suf) + 1:
                out.add(c[: -len(suf)])

    # 약칭
    for long, short in _ABBREV:
        for c in list(cands | out):
            if long in c:
                out.add(c.replace(long, short))

    out |= paren_aliases(raw, poi_type)     # "성신여대입구(돈암)" 의 '돈암', "동작(현충원)" 의 '현충원'
    out.discard(base)
    return {a for a in out if len(a) >= 2}


if __name__ == "__main__":
    for n, t in [("선릉", "SUBWAY_STATION"), ("서울대학교병원(본관)", "FACILITY"),
                 ("청량리역.롯데백화점", "BUS_STOP"), ("종로3가", "SUBWAY_STATION"), ("도곡초등학교앞", "BUS_STOP")]:
        print(n, "->", normalize_name(n), "|", to_jamo(n), "|", sorted(make_aliases(n, t)))
    from rapidfuzz import fuzz
    for q, tgt in [("선능력", "선릉역"), ("단공기", "당고개"), ("잠시랑", "잠실"), ("서울대병언", "서울대병원")]:
        print(f"{q}/{tgt}: jamo {fuzz.ratio(to_jamo(q), to_jamo(tgt)):.0f}  phonetic {fuzz.ratio(to_phonetic(q), to_phonetic(tgt)):.0f}  "
              f"[{to_phonetic(q)} | {to_phonetic(tgt)}]")

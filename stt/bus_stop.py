"""음성으로 말한 정류장 전체 이름을 찾는다. KB의 정식 이름만 읽고 별칭 검색은 기존 해석기에 맡긴다."""
import re
import unicodedata
from collections import defaultdict

from rapidfuzz import fuzz, process

from destination import CATEGORY_WORDS, GENERIC, PARTICLES, outside_place, outside_region, short_spoken
from intent import classify
from normalize import normalize_name, to_phonetic
from search import haversine_m

# 이름이 '역'이나 '동'으로 끝난다고 거기서 잘라 버리면 뒤의 출구·주민센터 등을 잃는다.
_PREFIX = re.compile(r"^(?:저기요|실례합니다|혹시)?(?:지금)?(?:여기에서|여기서|이곳에서)?")
_CUE = re.compile(r"까지|가려|가고싶|가는(?:길|버스|법|거)|가나요|가요$|어떻게가|(?:으로|로)?(?:가주|가줘|안내해|데려다)|찾아줘")
_STOP = re.compile(r"(?:버스)?정류[장소](?:으로|로|에|은|이요|요)?$")
_DIGITS = re.compile(r"[0-9]+")
_SINO = "공일이삼사오육칠팔구"
_ONES = ("", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉")
_TENS = ("", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔")
_NATIVE = {_TENS[n // 10] + _ONES[n % 10]: str(n) for n in range(1, 100)}
_NATIVE["스무"] = "20"
_COUNT = re.compile("(" + "|".join(sorted(_NATIVE, key=len, reverse=True)) + r")(?=번|단지|차|거리|통)")
# '네/내', '세/새' 등은 단위 바로 앞에서만 읽기 후보로 쓴다. 바뀐 후보는 반드시 확인한다.
_SOUND_COUNTS = {"내": "네", "새": "세", "열쇠": "열세", "연네": "열네", "연내": "열네", "연례": "열네", "투": "두"}
_HOMOPHONE = re.compile("(" + "|".join(sorted(_SOUND_COUNTS, key=len, reverse=True)) + r")(?=번출구|번승강장|단지|차)")
# 비슷한 발음으로 찾더라도 '삼 번 출구'를 '사 번 출구'로 바꾸지 않는다.
_UNIT = re.compile(r"([공영일이삼사오육칠팔구십백천]+)(번|단지|차|동|호선|가)")
_MIN_SOUND = 87
_LONG_SOUND = 82
_MARGIN = 3
_SAME_AREA_M = 400  # 길 양쪽 승강장은 묶고, 떨어져 있는 동명 정류장은 나눠 묻는다.


def stop_requested(text: str | None) -> bool:
    """'정류장에서 출발'은 출발지 단서이므로 목적지에 해당하는 부분만 확인한다."""
    tail = _compact(text or "").rsplit("에서", 1)[-1].rsplit("말고", 1)[-1]
    return bool(_STOP.search(_CUE.split(tail, maxsplit=1)[0]))


def partial_place(text: str, candidate: dict) -> bool:
    """짧은 구간의 점수가 1이어도 출구·단지 등 나머지 지명이 사라졌다면 확인한다."""
    parts = _CUE.split(_PREFIX.sub("", _compact(text), count=1), maxsplit=1)
    phrase = _STOP.sub("", parts[0])
    if not phrase:
        return False
    if len(parts) == 1 and not stop_requested(text) and not re.search(
            r"출구|단지|아파트|주민센터|상가|빌딩|밸리|[0-9]+동", phrase):
        return False
    name = _compact(re.sub(r"\([^)]*\)", "", candidate["name"]))
    matched = _compact(candidate.get("matched") or name)
    if phrase in GENERIC or (candidate["poi_type"] == "BUS_STOP" and name != matched and phrase != name):
        return True
    for term in (phrase, PARTICLES.sub("", phrase)):
        for form in (term, short_spoken(term)):
            if form and any(form.removesuffix("역") == v.removesuffix("역") for v in (matched, name)):
                return False
    return True


def _number(digits: str) -> str:
    """동 번호는 백 단위로 읽는다. 203 → 이백삼, 011 → 공일일."""
    if len(digits) > 4 or digits.startswith("0"):
        return "".join(_SINO[int(d)] for d in digits)
    parts = []
    for i, ch in enumerate(reversed(digits)):
        if ch != "0":
            parts.append(("" if i and ch == "1" else _SINO[int(ch)]) + ("", "십", "백", "천")[i])
    return "".join(reversed(parts))


def _compact(s: str) -> str:
    return re.sub(r"[^가-힣a-z0-9]", "", unicodedata.normalize("NFC", s).lower())


def _stop_key(name: str) -> str:
    # 점으로 이은 번호는 합쳐 읽지 않는다 (12.13단지).
    return _compact(_DIGITS.sub(lambda m: _number(m[0]), re.sub(r"\([^)]*\)", "", name)))


def _spoken(s: str) -> str:
    """한글 지명 전체를 숫자로 바꾸지 않고, 비교용 사본에서 번호를 한글로 읽는다."""
    s = _HOMOPHONE.sub(lambda m: _SOUND_COUNTS[m[0]], s)
    return _COUNT.sub(lambda m: _number(_NATIVE[m[0]]), _DIGITS.sub(lambda m: _number(m[0]), s))


class BusStopIndex:
    """한 KB당 한 번 만든다. 같은 이름의 정류장은 가까운 순서로 최대 세 지역을 보여 준다."""

    def __init__(self, kb):
        with kb._lock:
            rows = kb.con.execute("SELECT poi_id, name, poi_type FROM transit_poi ORDER BY poi_id").fetchall()
        stations = {pid for pid, _, kind in rows if kind == "SUBWAY_STATION"}
        self.station_keys = {_spoken(_compact(t)) for t, ids in kb.term_to_pois.items() if not stations.isdisjoint(ids)}
        self.kb = kb
        self.names = defaultdict(list)
        self.entrances = defaultdict(set)
        for pid, name, kind in rows:
            if kind != "BUS_STOP" or "미정차" in name:
                continue
            key = _stop_key(name)
            if key:
                self.names[key].append(pid)
                entrance = re.fullmatch(r"(.{3,}?)\d+번출입구", _compact(name))
                if entrance:
                    self.entrances[_spoken(entrance[1])].add(key)
        self.keys = list(self.names)
        self.sounds = [to_phonetic(k) for k in self.keys]

    @staticmethod
    def _request(text: str) -> str:
        if not text or len(text) > 160 or outside_place(text) or outside_region(text):
            return ""
        compact = _PREFIX.sub("", _compact(text), count=1)
        if "에서" in compact or "말고" in compact or classify(text) in ("AFFIRM", "DENY", "CANCEL", "REPEAT"):
            return ""
        return compact

    def _match(self, compact: str) -> tuple[str, float, str] | None:
        parts = _CUE.split(compact, maxsplit=1)
        explicit = _STOP.search(parts[0])
        phrase = _STOP.sub("", parts[0])
        if not phrase or phrase in GENERIC or phrase in CATEGORY_WORDS:
            return None
        key = _spoken(phrase)
        if not explicit and (key in self.station_keys or short_spoken(key) in self.station_keys):
            return None
        if key in self.names:
            return key, 1.0, phrase
        # 대학 통칭과 정류장 별칭이 이미 정확하게 맞으면 다른 장소와 발음으로 겨루지 않는다.
        term = normalize_name(phrase)
        if term in self.kb.term_to_pois or short_spoken(term) in self.kb.term_to_pois:
            return None
        if not explicit and phrase.endswith("역"):
            return None
        if len(key) < (3 if explicit else 4) or len(key) > 40 or not (explicit or len(parts) > 1):
            return None
        # 소리가 비슷한 경우는 전체 이름이 충분히 길고 후보가 뚜렷할 때만 확인 질문을 한다.
        # 긴 이름은 한두 음절이 달라도 단서가 많다. 짧은 이름에는 더 높은 기준을 적용한다.
        threshold = _LONG_SOUND if len(key) >= 6 or (explicit and len(key) >= 4) else _MIN_SOUND
        numbers = _UNIT.findall(key)
        hits = process.extract(to_phonetic(key), self.sounds, scorer=fuzz.ratio, limit=8, score_cutoff=threshold - _MARGIN)
        hits = [h for h in hits if _UNIT.findall(self.keys[h[2]]) == numbers]
        if not hits or hits[0][1] < threshold or (len(hits) > 1 and hits[0][1] - hits[1][1] < _MARGIN):
            return None
        best = self.keys[hits[0][2]]
        # 약한 발음 후보가 지명 두 음절 이상을 생략하면 다른 장소일 수 있다.
        if hits[0][1] < _MIN_SOUND and len(key) - len(best) >= 2:
            return None
        if not explicit and (best in self.station_keys or best.endswith("역")):
            return None
        return best, min(0.99, hits[0][1] / 100), phrase

    def candidates(self, text: str, raw_text: str | None, xy) -> list[dict]:
        """보정이 이름 일부를 바꿔 버린 경우 1차 전사의 전체 이름도 비교한다."""
        request = self._request(text)
        if not request:
            return []
        raw = self._match(self._request(raw_text)) if raw_text and raw_text != text else None
        match = raw if raw and raw[1] == 1 else self._match(request)
        # 발음 유사도가 높아져도 원래 들은 출구·단지 번호가 바뀌면 원문을 우선한다.
        if raw and (not match or raw[1] > match[1] or
                    (_UNIT.findall(raw[0]) and _UNIT.findall(raw[0]) != _UNIT.findall(match[0]))):
            match = raw
        if not match:
            # 공원 이름 뒤에 번호만 빠졌다면, 미정차 지점 대신 실제 출입구를 보여 준다.
            phrase = _STOP.sub("", _CUE.split(request, maxsplit=1)[0])
            key = _spoken(phrase)
            if key in self.entrances and (key not in self.station_keys or stop_requested(text)):
                entries = [self._choices(k, xy, 0.9, phrase, True)[0] for k in sorted(self.entrances[key])]
                return sorted(entries, key=lambda c: c["distance_m"])[:3]
            return []
        key, score, phrase = match
        return self._choices(key, xy, score, phrase, bool(raw_text and raw_text != text))

    def _choices(self, key: str, xy, score: float, phrase: str, corrected: bool) -> list[dict]:
        def distance(p):
            return haversine_m(*xy, p["x"], p["y"])

        places = [self.kb.poi(pid) for pid in self.names[key]]
        places.sort(key=lambda p: (_compact(p["name"]) != phrase, "(" in p["name"], distance(p)))
        distinct = []
        for p in places:
            if all(haversine_m(p["x"], p["y"], q["x"], q["y"]) > _SAME_AREA_M for q in distinct):
                distinct.append(p)
            if len(distinct) == 3:
                break
        result = []
        for p in distinct:
            confirm = score < 1 or corrected or _compact(p["name"]) != phrase or len(distinct) > 1
            c = {**p, "matched": p["name_norm"], "score": score, "jamo_sim": score,
                 "distance_m": int(distance(p)), "confirm_stop": confirm}
            if len(distinct) > 1:
                c["stop_hint"] = self._hint(p)
            result.append(c)
        return result

    def _hint(self, p: dict) -> str:
        stations = self.kb.nearest((p["x"], p["y"]), limit=1)
        number = p.get("ars_id")
        label = f"정류장 {number}" if number else p["poi_id"]
        if stations:
            station = stations[0]
            name = station["name"].split("(")[0].strip()
            if not name.endswith("역"):
                name += "역"
            return f"{name}에서 {station['distance_m']}m · {label}"
        return label

    def alternatives(self, text: str, top: dict, xy) -> list[dict]:
        """역의 별칭과 정류장 정식 이름이 겹치면 양쪽을 제시한다. 명시적인 역 요청은 유지한다."""
        if "confirm_stop" in top:
            return []
        phrase = _STOP.sub("", _CUE.split(self._request(text), maxsplit=1)[0])
        if top["poi_type"] == "SUBWAY_STATION":
            if phrase.endswith("역") or phrase in GENERIC or phrase in CATEGORY_WORDS:
                return []
            key = _spoken(phrase)
            if key in self.names:
                return [top, *self._choices(key, xy, top["score"], phrase, True)[:2]]
        elif top["poi_type"] == "BUS_STOP":
            key = _stop_key(top["name"])
            if len(self.names.get(key, [])) > 1:
                choices = self._choices(key, xy, top["score"], phrase, True)
                if len(choices) > 1:
                    return choices
        return []

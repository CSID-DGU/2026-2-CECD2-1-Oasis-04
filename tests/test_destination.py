"""목적지 정확 일치 찾기 테스트 (tests/fixtures 로 만든 작은 지식베이스, 모델 없이 돈다)."""
from destination import exact_candidates, heard_as_is, outside_region
from search import TransitKB


def test_heard_as_is_tells_corrected_destinations_apart():
    # 1차 인식에 이미 있던 이름 → 보정으로 생긴 목적지가 아니다 ('역' 유무, 띄어쓰기, 한글 숫자, 통칭은 같은 말)
    assert heard_as_is("선릉역 가려면", "선릉역")
    assert heard_as_is("선릉 가려면 어떻게 가", "선릉역")
    assert heard_as_is("선릉 역 가려면", "선릉")
    assert heard_as_is("종로 삼가 가려고요", "종로3가")
    assert heard_as_is("고터 가요", "고터")
    # 보정이 다른 이름으로 바꿨다 → /resolve 가 바로 안내하지 않고 확인한다
    assert not heard_as_is("신릉역 가려면", "선릉역")
    assert not heard_as_is("설렘역 가려면", "선릉")
    assert heard_as_is("아무 말", "")          # 표기가 없으면 판단하지 않는다


def names(cands):
    return [c["name"] for c in cands]


def test_exact_name_and_particles(kb_dir):
    kb = TransitKB(kb_dir, use_embedding=False)
    got = exact_candidates("선릉역 가려는데요", kb)
    assert names(got)[0].startswith("선릉")
    # 표본에는 '선릉역' 버스 정류장도 있다. 이름이 같으면 지하철역이 먼저 온다
    assert got[0]["poi_type"] == "SUBWAY_STATION" and any(c["poi_type"] == "BUS_STOP" for c in got)
    assert got[0]["score"] >= max(c["score"] for c in got)
    assert names(exact_candidates("청량리로 가 주세요", kb))[0].startswith("청량리")
    assert names(exact_candidates("종로 삼가 가려는데요", kb))[0] == "종로3가"       # 숫자 읽기 정규화


def test_old_name_resolves_through_alias(kb_dir):
    kb = TransitKB(kb_dir, use_embedding=False)
    got = exact_candidates("당고개 가려고요", kb)      # kb/data/extra_aliases.csv: 불암산 ← 당고개
    assert got and got[0]["name"] == "불암산" and got[0]["matched"] == "당고개"


def test_station_wins_over_incidental_words(kb_dir):
    kb = TransitKB(kb_dir, use_embedding=False)
    got = exact_candidates("아이고 다리 아파 죽겠네 선릉 좀 갑시다", kb)
    assert got and got[0]["name"].startswith("선릉")
    assert all(c["poi_type"] == "SUBWAY_STATION" or c["name"].startswith("선릉") for c in got)


class _TwinKB:
    """서울 지식베이스의 동음 한 쌍만 담은 가짜: 안암역 [아남] 과 '아남'(아남.대우아파트 정류장의 별칭)"""
    term_to_pois = {"아남": {"BUS_1"}, "안암": {"SUB_1"}, "안암역": {"SUB_1"}}
    places = {"SUB_1": ("안암(고대병원앞)", "SUBWAY_STATION"), "BUS_1": ("아남.대우아파트", "BUS_STOP")}

    def search(self, query, kiosk_xy=None, k=5):
        out = []
        for term, pids in self.term_to_pois.items():
            sim = 1.0 if term == query else 0.92 if {term, query} == {"아남역", "안암역"} else 0.0
            out += [{"poi_id": p, "name": self.places[p][0], "poi_type": self.places[p][1], "score": sim, "jamo_sim": sim,
                     "matched": term} for p in pids if sim]
        return sorted(out, key=lambda c: -c["score"])[:k]


def test_said_station_also_offers_station_that_sounds_the_same():
    got = exact_candidates("아남역 가는 길 좀 알려 줘요", _TwinKB())
    assert names(got) == ["안암(고대병원앞)", "아남.대우아파트"]      # 역을 앞세우고, 같은 점수라 /resolve 가 되묻는다
    assert got[0]["score"] == got[1]["score"]
    assert [c["matched"] for c in got] == ["안암역", "아남"]       # 표기가 달라야 /resolve 가 한 목적지로 합치지 않는다
    assert names(exact_candidates("아남 가는 길 좀 알려 줘요", _TwinKB())) == ["아남.대우아파트"]   # '역' 이라고 하지 않았으면 그대로


def test_generic_words_and_unknown_places_give_nothing(kb_dir):
    kb = TransitKB(kb_dir, use_embedding=False)
    assert exact_candidates("병원 가려는데요", kb) == []
    assert exact_candidates("네 맞아요", kb) == []
    assert exact_candidates("대전시청 가려는데요", kb) == []


def test_outside_region():
    assert outside_region("대전시청 가려는데요") == "대전"
    assert outside_region("부산역 가는 길 알려 주세요") == "부산"
    assert outside_region("세종문화회관 가려는데요") is None      # 서울에서 쓰는 이름과 겹치는 지역은 보지 않는다
    assert outside_region("분당선 타려면 어디로 가요") is None
    assert outside_region("선릉역 가려는데요") is None


def test_outside_place_even_when_heard_with_a_space():
    from destination import outside_place

    # 이름은 '서울'로 시작하지만 과천에 있는 곳: '서울대' 로 서울대입구역을 찾지 않고 범위 밖으로 본다
    assert outside_place("서울대공원 가려는데요") == "서울대공원"
    assert outside_place("서울대 공원 가려는데요") == "서울대공원"          # 음성 인식이 띄어 쓴 경우
    assert outside_place("서울대병원 가려는데요") is None
    assert outside_place("서울대 가려는데요") is None


def test_spoken_long_university_names_are_shortened():
    from destination import _forms, short_spoken

    assert "동국대" in _forms("동국대학교")             # 지식베이스에는 '동국대'(동국대입구 정류장) 만 있다
    assert "이화여대" in _forms("이화여자대학교")
    assert "서울대병원" in _forms("서울대학교병원")
    assert _forms("동국대학교")[0] == "동국대학교"       # 말한 그대로가 먼저다 ('홍익대학교' 정류장처럼 긴 이름도 있다)
    assert short_spoken("한양대학교") == "한양대" and short_spoken("선릉") == "선릉"   # 음성 보정도 같은 규칙을 쓴다


def test_category_word_must_name_the_place():
    from destination import is_category_place

    assert is_category_place("김포공항", "공항") and not is_category_place("공항시장", "공항")
    assert is_category_place("강변(동서울터미널)", "터미널") and is_category_place("경동시장앞", "시장")
    assert is_category_place("효창공원앞", "공원") and is_category_place("녹사평(용산구청)", "구청")
    assert not is_category_place("서울대학교병원", "대학교")          # 대학교 병원은 대학교가 아니다
    assert is_category_place("홍익대학교", "대학교")


def test_category_with_one_place_gives_it_without_asking(kb_dir):
    from destination import category_question

    kb = TransitKB(kb_dir, use_embedding=False)
    q = category_question("시장 가려는데요", kb)                    # 표본의 시장은 경동시장앞 정류장 하나
    assert q["ask"] is None and names(q["candidates"]) == ["경동시장앞"]


def test_number_question_asks_which_ga(kb_dir):
    from destination import apply_context, number_question

    kb = TransitKB(kb_dir, use_embedding=False)
    q = number_question("종로 가려는데요", kb, (126.9918, 37.5704))
    assert q["ask"]["type"] == "NUMBER" and q["ask"]["stem"] == "종로" and q["ask"]["numbers"] == [3, 5]
    assert q["ask"]["text"].startswith("종로 몇 가로 가세요?")
    assert names(q["candidates"]) == ["종로3가", "종로5가"]          # 가까운 순
    # 번호까지 말했으면 묻지 않는다 (정확 일치가 먼저 잡는다)
    assert number_question("종로 삼가 가려는데요", kb) is None or names(exact_candidates("종로 삼가 가려는데요", kb))[0] == "종로3가"
    assert number_question("선릉역 가려는데요", kb) is None
    # 되묻기에 대한 짧은 답을 줄기와 합친다
    assert apply_context("삼가요", q["ask"]) == "종로3가"
    assert apply_context("5가", q["ask"]) == "종로5가"
    assert apply_context("선릉역 갈게요", q["ask"]) == "선릉역 갈게요"
    assert apply_context("삼가요", None) == "삼가요"
    assert names(exact_candidates(apply_context("오가요", q["ask"]), kb))[0] == "종로5가"


def test_ask_stems_are_the_stems_number_question_asks_about(kb_dir):
    from destination import ask_stems

    kb = TransitKB(kb_dir, use_embedding=False)
    stems = ask_stems(kb)
    assert "종로" in stems                    # 표본의 종로3가·종로5가 → 음성 보정은 '종로'를 고치지 않고 /resolve 가 되묻는다
    assert "종로3가" not in stems and "선릉" not in stems


class _AliasKB:
    """'서울시청' 이 정류장의 이름이면서 시청역의 별칭(통칭)인 경우만 담은 가짜 지식베이스"""
    term_to_pois = {"서울시청": {"BUS_1", "SUB_1"}}
    places = {"SUB_1": ("시청", "SUBWAY_STATION"), "BUS_1": ("서울시청", "BUS_STOP")}

    def search(self, query, kiosk_xy=None, k=5):
        if query not in self.term_to_pois:
            return []
        out = [{"poi_id": p, "name": self.places[p][0], "poi_type": self.places[p][1], "score": 0.9 if p == "BUS_1" else 0.8,
                "jamo_sim": 1.0, "matched": query} for p in self.term_to_pois[query]]
        return sorted(out, key=lambda c: -c["score"])[:k]


def test_station_alias_wins_over_bus_stop_with_that_name():
    got = exact_candidates("서울시청 가려면 어떻게 가요", _AliasKB())
    assert names(got) == ["시청", "서울시청"]                     # 통칭으로 부른 역이 이름이 같은 정류장보다 앞
    assert got[0]["score"] == got[1]["score"]                     # 같은 목적지로 합쳐져 역이 남는다 (/resolve collapse)


def test_choice_text_has_no_names_and_is_short():
    from destination import choice_text

    assert choice_text(["SUBWAY_STATION", "BUS_STOP"]) == "역과 정류장 중 어디로 가세요?"
    assert choice_text(["SUBWAY_STATION", "SUBWAY_STATION", "BUS_STOP"]) == "역과 정류장 중 어디로 가세요?"
    assert choice_text(["SUBWAY_STATION", "SUBWAY_STATION"]) == "어느 역으로 가세요?"
    assert choice_text(["BUS_STOP", "BUS_STOP"]) == "어느 정류장으로 가세요?"
    assert choice_text(["PLACE", "BUS_STOP"]) == "어디로 가세요?"
    assert all(len(choice_text(t)) <= 40 for t in (["SUBWAY_STATION", "BUS_STOP"], ["BUS_STOP"] * 3))   # 팀 요청 #18

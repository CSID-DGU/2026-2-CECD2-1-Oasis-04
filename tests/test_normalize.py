from normalize import make_aliases, normalize_name, pron_keys, pron_variants, to_jamo, to_phonetic
from rapidfuzz import fuzz


def test_normalize_name_strips_paren_space_punct():
    assert normalize_name("서울대학교병원(본관)") == "서울대학교병원"
    assert normalize_name(" 종로 3가 ") == "종로3가"
    assert normalize_name("청량리.청과물도매시장(중)") == "청량리청과물도매시장"


def test_normalize_korean_numerals_before_ga_hoseon():
    assert normalize_name("종로삼가") == "종로3가"
    assert normalize_name("종로 삼가역") == "종로3가역"
    assert normalize_name("을지로사가") == "을지로4가"
    assert normalize_name("사호선") == "4호선"
    assert normalize_name("이십일번") == "21번"
    assert normalize_name("이가 아파") == "이가아파"   # '가' 앞이라도 뒤에 한글이 이어지면 그대로
    assert normalize_name("삼성역") == "삼성역"


def test_aliases_for_subway_add_yeok_suffix():
    assert "선릉역" in make_aliases("선릉", "SUBWAY_STATION")
    # 괄호 부제는 표준형에서 빠지고, 역 접미사 변형이 별칭으로 붙는다
    assert normalize_name("청량리(서울시립대입구)") == "청량리"
    assert "청량리역" in make_aliases("청량리(서울시립대입구)", "SUBWAY_STATION")


def test_aliases_split_compound_bus_stop_names():
    al = make_aliases("청량리역.롯데백화점", "BUS_STOP")
    assert {"청량리", "청량리역", "롯데백화점"} <= al


def test_aliases_abbreviations():
    assert "서울대병원" in make_aliases("서울대학교병원", "FACILITY")
    assert "도곡초교" in make_aliases("도곡초등학교", "BUS_STOP")


def test_phonetic_key_brings_misrecognitions_closer():
    # 자모 비교보다 발음 키 비교에서 정답이 더 가까워야 한다
    for wrong, right in [("선능력", "선릉역"), ("단공기", "당고개")]:
        j = fuzz.ratio(to_jamo(wrong), to_jamo(right))
        p = fuzz.ratio(to_phonetic(wrong), to_phonetic(right))
        assert p >= j, (wrong, right, j, p)


def test_phonetic_key_merges_nasal_batchim_and_ae_e():
    assert to_phonetic("당") == to_phonetic("단")
    assert to_phonetic("개") == to_phonetic("게")


def test_pron_variants_follow_korean_sound_rules():
    assert pron_variants("선릉")[0] == "설릉"            # 유음화 (ㄴㄴ 으로 읽는 사람도 있어 '선능' 도 만든다)
    assert "선능" in pron_variants("선릉")
    assert pron_variants("신림")[0] == "실림"
    assert pron_variants("독립문") == ["동님문"]          # ㄹ의 비음화 + 비음화
    assert pron_variants("청량리") == ["청냥니"]
    assert pron_variants("공릉") == ["공능"]
    assert pron_variants("왕십리") == ["왕심니"]          # normalize_name 의 '왕10리' 를 '왕십리' 로 되읽어서
    assert pron_variants("종로3가") == ["종노삼가"]
    assert pron_variants("압구정") == ["압꾸정"]          # 된소리
    assert pron_variants("백화점") == ["배콰점"]          # 거센소리


def test_pron_variants_keep_each_way_people_say_it():
    assert pron_variants("학여울") == ["하겨울", "항녀울"]       # 받침이 넘어가거나, ㄴ이 덧나거나
    assert pron_variants("서울역") == ["서우력", "서울력"]
    assert "시청녁" in pron_variants("시청역")
    assert "저놔국" in pron_variants("전화국")                   # ㅎ 약화


def test_pron_keys_match_spellings_written_as_heard():
    for heard, name in [("설릉", "선릉"), ("왕심니", "왕십리"), ("동님문", "독립문"), ("항녀울", "학여울"),
                        ("하겨울", "학여울"), ("청냥니", "청량리"), ("종노3가", "종로3가"), ("물래", "문래")]:
        assert set(pron_keys(heard, n_insert=False)) & set(pron_keys(name)), (heard, name)   # 검색이 쓰는 방식 그대로
    assert not set(pron_keys("신림")) & set(pron_keys("선릉"))


def test_heard_side_leaves_out_added_n():
    # 들은 말(질의)에는 덧나는 ㄴ을 넣지 않는다. 표기 쪽에만 있으면 '서울력' 이라고 들은 말도 서울역을 찾는다
    assert pron_variants("서울역", n_insert=False) == ["서우력"]
    assert pron_variants("학여울", n_insert=False) == ["하겨울"]
    assert set(pron_keys("서울력", n_insert=False)) & set(pron_keys("서울역"))

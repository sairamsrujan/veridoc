import pytest
from hypothesis import given
from hypothesis import strategies as st

from veridoc import mrz

# ICAO Doc 9303 Part 4 specimen passport ("ERIKSSON, ANNA MARIA", Utopia).
SPECIMEN_L2 = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"


def test_char_values():
    assert mrz.char_value("0") == 0
    assert mrz.char_value("9") == 9
    assert mrz.char_value("A") == 10
    assert mrz.char_value("Z") == 35
    assert mrz.char_value("<") == 0
    with pytest.raises(ValueError):
        mrz.char_value("a")


def test_specimen_check_digits():
    res = mrz.validate_td3_line2(SPECIMEN_L2)
    assert res.document_number and res.birth_date and res.expiry_date
    assert res.optional_data and res.composite
    assert res.all_valid is True


def test_compose_reproduces_specimen():
    td3 = mrz.parse_td3_line2(SPECIMEN_L2)
    assert td3.line2() == SPECIMEN_L2


def test_stale_mrz_after_naive_edit_is_caught():
    # Naive forger: changes the printed birth date but leaves the MRZ alone.
    # The MRZ itself stays internally valid; only the MRZ-vs-printed comparison catches it.
    printed_new_dob = mrz.date_to_yymmdd("12.08.1964")
    assert mrz.parse_td3_line2(SPECIMEN_L2).birth_date != printed_new_dob
    assert mrz.validate_td3_line2(SPECIMEN_L2).all_valid is True


def test_careful_forger_recomputes_everything():
    forged = mrz.replace_fields(SPECIMEN_L2, birth_date="640812")
    assert forged != SPECIMEN_L2
    assert mrz.validate_td3_line2(forged).all_valid is True
    assert mrz.parse_td3_line2(forged).birth_date == "640812"


def test_partial_edit_without_recompute_fails():
    # Change the birth date digits but keep the old check digits.
    bad = SPECIMEN_L2[:13] + "640812" + SPECIMEN_L2[19:]
    res = mrz.validate_td3_line2(bad)
    assert res.birth_date is False
    assert res.all_valid is False


def test_unreadable_line_is_none_not_false():
    # An OCR error must be reported as "could not check", never as "valid" or "forged".
    assert mrz.validate_td3_line2("L898902C3").all_valid is None
    assert mrz.validate_td3_line2(SPECIMEN_L2[:-1] + "?").all_valid is None


@pytest.mark.parametrize("printed,expected", [
    ("14.08.1994", "940814"), ("20-11-1991", "911120"), ("01 02 2030", "300201"),
    ("28.09.1974.", "740928"), ("02 Jan 87", "870102"), ("17 Mar 23", "230317"), ("25 Okt 24", "241025"),
])
def test_date_to_yymmdd(printed, expected):
    assert mrz.date_to_yymmdd(printed) == expected


@given(pos=st.integers(min_value=0, max_value=5), new=st.integers(min_value=0, max_value=9))
def test_any_single_digit_change_in_a_date_breaks_its_check_digit(pos, new):
    # Weights 7, 3, 1 are coprime with 10, so a single-digit change in a numeric field
    # always changes the check digit. (Not true for letters: '0'->'A' differs by 10.)
    td3 = mrz.parse_td3_line2(SPECIMEN_L2)
    old = td3.birth_date
    if int(old[pos]) == new:
        return
    changed = old[:pos] + str(new) + old[pos + 1:]
    assert mrz.check_digit(changed) != mrz.check_digit(old)


def test_careful_forger_keeps_issuer_filler_convention():
    # MIDV grc_passport style: empty optional data with check digit '0' instead of '<'.
    line = "AP48151996GRC7812042F2411026<<<<<<<<<<<<<<00"
    assert mrz.validate_td3_line2(line).all_valid
    forged = mrz.replace_fields(line, birth_date="731204")
    assert forged[42] == "0"
    assert mrz.validate_td3_line2(forged).all_valid
    changed = [i for i, (a, b) in enumerate(zip(line, forged, strict=True)) if a != b]
    assert all(13 <= i <= 19 or i == 43 for i in changed)


def test_repair_filler_restores_a_dropped_or_extra_chevron():
    truth = "C772759751AZE8410191F2109158K1JYV66<<<<<<<10"
    assert mrz.repair_filler(truth.replace("<<<<<<<", "<<<<<<")) == truth
    assert mrz.repair_filler(truth.replace("<<<<<<<", "<<<<<<<<")) == truth
    assert mrz.repair_filler(truth) == truth


def test_repair_filler_cannot_hide_a_wrong_digit():
    truth = "C772759751AZE8410191F2109158K1JYV66<<<<<<<10"
    misread = truth.replace("8410191", "8410181").replace("<<<<<<<", "<<<<<<")
    repaired = mrz.repair_filler(misread)
    assert len(repaired) == 44
    assert mrz.validate_td3_line2(repaired).all_valid is False

from src.matching.features import get_computer
from src.matching.features.cross_field import (
    compute_cross_field_features,
)


class TestJaroWinkler:
    def test_identical_strings(self):
        c = get_computer("jaro_winkler")
        r = c.compute("John", "John", "name")
        assert r["name_jaro_winkler"] == 1.0
        assert r["name_either_missing"] is False

    def test_similar_strings(self):
        c = get_computer("jaro_winkler")
        r = c.compute("John", "Jon", "name")
        assert r["name_jaro_winkler"] > 0.8

    def test_missing_value(self):
        c = get_computer("jaro_winkler")
        r = c.compute(None, "John", "name")
        assert r["name_jaro_winkler"] is None
        assert r["name_either_missing"] is True


class TestLevenshtein:
    def test_identical(self):
        c = get_computer("levenshtein")
        r = c.compute("Smith", "Smith", "last")
        assert r["last_levenshtein_norm"] == 1.0

    def test_one_edit(self):
        c = get_computer("levenshtein")
        r = c.compute("Smith", "Smyth", "last")
        assert 0.7 < r["last_levenshtein_norm"] < 1.0


class TestExact:
    def test_case_insensitive(self):
        c = get_computer("exact")
        r = c.compute("John", "john", "name")
        assert r["name_exact"] is True

    def test_not_exact(self):
        c = get_computer("exact")
        r = c.compute("John", "Jane", "name")
        assert r["name_exact"] is False


class TestContains:
    def test_contains(self):
        c = get_computer("contains")
        r = c.compute("Robert", "Rob", "name")
        assert r["name_contains"] is True

    def test_not_contains(self):
        c = get_computer("contains")
        r = c.compute("John", "Jane", "name")
        assert r["name_contains"] is False


class TestStartsWith:
    def test_startswith(self):
        c = get_computer("startswith")
        r = c.compute("J.", "John", "name")
        assert r["name_startswith"] is True


class TestSoundex:
    def test_phonetic_match(self):
        c = get_computer("soundex")
        r = c.compute("Smith", "Smyth", "last")
        assert r["last_soundex_match"] is True

    def test_phonetic_no_match(self):
        c = get_computer("soundex")
        r = c.compute("Smith", "Jones", "last")
        assert r["last_soundex_match"] is False


class TestMetaphone:
    def test_phonetic_match(self):
        c = get_computer("metaphone")
        r = c.compute("Catherine", "Katherine", "name")
        assert r["name_metaphone_match"] is True


class TestTokenOverlap:
    def test_full_overlap(self):
        c = get_computer("token_overlap")
        r = c.compute("New York", "new york", "city")
        assert r["city_token_overlap"] == 1.0

    def test_partial_overlap(self):
        c = get_computer("token_overlap")
        r = c.compute("New York City", "New York", "city")
        assert 0 < r["city_token_overlap"] < 1.0


class TestEmailFeatures:
    def test_email_exact(self):
        c = get_computer("email_exact")
        r = c.compute("john@test.com", "JOHN@TEST.COM", "email")
        assert r["email_email_exact"] is True

    def test_email_domain(self):
        c = get_computer("email_domain")
        r = c.compute("john@gmail.com", "jane@gmail.com", "email")
        assert r["email_email_domain_match"] is True

    def test_email_local_jw(self):
        c = get_computer("email_local_jw")
        r = c.compute("john@test.com", "jon@test.com", "email")
        assert r["email_email_local_jw"] > 0.8


class TestPhoneFeatures:
    def test_phone_exact_digits(self):
        c = get_computer("phone_exact_digits")
        r = c.compute("555-1234", "(555) 1234", "phone")
        assert r["phone_phone_exact_digits"] is True

    def test_phone_digit_overlap(self):
        c = get_computer("phone_digit_overlap")
        r = c.compute("555-1234", "555-1243", "phone")
        assert r["phone_phone_digit_overlap"] > 0.5

    def test_phone_transposed(self):
        c = get_computer("phone_transposed")
        r = c.compute("555-1234", "555-1243", "phone")
        assert r["phone_phone_transposed"] is True


class TestDateFeatures:
    def test_date_exact(self):
        c = get_computer("date_exact")
        r = c.compute("2024-01-15", "2024-01-15", "signup")
        assert r["signup_date_exact"] is True

    def test_date_diff(self):
        c = get_computer("date_diff_days")
        r = c.compute("2024-01-15", "2024-01-18", "signup")
        assert r["signup_date_diff_days"] == 3

    def test_date_within_tolerance(self):
        c = get_computer("date_within_tolerance")
        r = c.compute("2024-01-15", "2024-01-17", "signup")
        assert r["signup_date_within_tolerance"] is True


class TestAddressFeatures:
    def test_normalized_exact(self):
        c = get_computer("address_normalized_exact")
        r = c.compute("123 Main Street", "123 Main St", "addr")
        assert r["addr_address_normalized_exact"] is True


class TestCrossField:
    def test_cross_field_features(self):
        features = {
            "name_exact": True,
            "name_either_missing": False,
            "email_exact": False,
            "email_either_missing": False,
            "email_jaro_winkler": 0.9,
            "name_jaro_winkler": 1.0,
        }
        result = compute_cross_field_features(
            features, ["name", "email"],
        )
        assert result["num_fields_exact_match"] == 1
        assert result["any_field_exact"] is True
        assert result["num_fields_missing"] == 0

    def test_all_missing(self):
        features = {
            "name_either_missing": True,
            "email_either_missing": True,
        }
        result = compute_cross_field_features(
            features, ["name", "email"],
        )
        assert result["num_fields_missing"] == 2
        assert result["any_field_exact"] is False

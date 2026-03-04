import pandas as pd

from src.data.profiler import SemanticType, profile_columns


def test_detects_email():
    df = pd.DataFrame({"email": ["john@example.com", "jane@test.org", "bob@mail.co", "x@y.io"]})
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.EMAIL


def test_detects_phone():
    df = pd.DataFrame({
        "contact": ["555-123-4567", "(800) 555-0100", "+1 212 555 1234", "800.555.0199"],
    })
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.PHONE


def test_detects_person_name_by_column_name():
    df = pd.DataFrame({"first_name": ["John", "Jane", "Robert", "Maria"]})
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.PERSON_NAME


def test_detects_company_by_column_name():
    df = pd.DataFrame({"company": ["Acme Corp", "Widget Inc", "Test LLC"]})
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.COMPANY_NAME


def test_detects_postal_code():
    df = pd.DataFrame({"code": ["10001", "90210", "30301", "60601", "02134"]})
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.POSTAL_CODE


def test_detects_zip_by_name():
    df = pd.DataFrame({"zip_code": ["10001", "90210", "30301"]})
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.POSTAL_CODE


def test_detects_date():
    df = pd.DataFrame({"signup_date": ["2024-01-15", "2024-02-20", "2024-03-10"]})
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.DATE


def test_detects_address_by_name():
    df = pd.DataFrame({"street_address": ["123 Main St", "456 Oak Ave", "789 Elm Blvd"]})
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.STREET_ADDRESS


def test_detects_city_by_name():
    df = pd.DataFrame({"city": ["New York", "Los Angeles", "Chicago"]})
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.CITY


def test_profile_stats():
    df = pd.DataFrame({
        "first_name": ["John", "Jane", None, "Robert"],
        "email": ["a@b.com", "c@d.com", "e@f.com", "g@h.com"],
    })
    profiles = profile_columns(df)
    name_profile = profiles[0]
    assert name_profile.null_count == 1
    assert name_profile.unique_count == 3
    assert name_profile.avg_length > 0
    assert len(name_profile.sample_values) <= 5


def test_detects_categorical_low_cardinality():
    df = pd.DataFrame({"status": ["active"] * 50 + ["inactive"] * 50})
    profiles = profile_columns(df)
    assert profiles[0].semantic_type == SemanticType.CATEGORICAL


def test_empty_column():
    df = pd.DataFrame({"empty": [None, None, None]})
    profiles = profile_columns(df)
    assert profiles[0].null_count == 3
    assert profiles[0].unique_count == 0


def test_multiple_columns():
    df = pd.DataFrame({
        "first_name": ["John", "Jane"],
        "email": ["j@x.com", "j@y.com"],
        "phone": ["555-1234", "555-5678"],
    })
    profiles = profile_columns(df)
    types = {p.column_name: p.semantic_type for p in profiles}
    assert types["first_name"] == SemanticType.PERSON_NAME
    assert types["email"] == SemanticType.EMAIL
    assert types["phone"] == SemanticType.PHONE

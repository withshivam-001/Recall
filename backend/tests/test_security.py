from app.core.security import hash_password, verify_password, refresh_hash, token_pair, decode_access


def test_password_hash_round_trip():
    encoded = hash_password("a-long-demo-password")
    assert encoded != "a-long-demo-password"
    assert verify_password("a-long-demo-password", encoded)
    assert not verify_password("wrong-password", encoded)


def test_refresh_tokens_are_hashed_deterministically():
    assert refresh_hash("opaque-token") == refresh_hash("opaque-token")
    assert refresh_hash("opaque-token") != "opaque-token"


def test_access_token_contains_identity_and_workspace():
    access, refresh = token_pair("user-id", "workspace-id")
    assert refresh
    claims = decode_access(access)
    assert claims["sub"] == "user-id"
    assert claims["wid"] == "workspace-id"

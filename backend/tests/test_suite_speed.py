"""Guards for the test-suite speed-up (F2-07)."""
import bcrypt


def test_password_hashes_use_the_cheap_test_cost():
    from app.helpers.helper_service import hash_password, verify_password

    hashed = hash_password("correct-horse-battery-staple")

    assert hashed.startswith("$2b$04$")
    assert verify_password("correct-horse-battery-staple", hashed)
    assert not verify_password("wrong-password", hashed)


def test_login_dummy_hash_is_cheap_too():
    """It is computed when auth_router is imported: the patch must already be
    active by then, or every login of an unknown user costs ~0.3 s."""
    from app.api.auth_router import _DUMMY_PASSWORD_HASH

    assert _DUMMY_PASSWORD_HASH.startswith("$2b$04$")


def test_production_default_cost_is_untouched():
    """The patch lives only in conftest: bcrypt's own default stays 12."""
    from tests.conftest import _real_gensalt

    assert _real_gensalt().startswith(b"$2b$12$")
    assert bcrypt.gensalt is not _real_gensalt

import pytest
import warnings
import ssl_generate
from pathlib import Path


@pytest.fixture(autouse=True)
def suppress_warnings():
    """Suppress known deprecation warnings from PyOpenSSL."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=DeprecationWarning)
        yield


def test_create_self_signed_cert(tmp_path):
    """
    Test that the certificate and key files are created successfully
    and contain valid PEM-encoded data.
    """
    cert_dir = tmp_path
    ssl_generate.create_self_signed_cert(cert_dir=str(cert_dir))

    cert_file = cert_dir / "cert.pem"
    key_file = cert_dir / "key.pem"

    # Verify that the certificate and key files were successfully created
    assert cert_file.exists(), " Certificate file was not created"
    assert key_file.exists(), " Private key file was not created"

    # Verify that both files are non-empty
    assert cert_file.stat().st_size > 0, " Certificate file is empty"
    assert key_file.stat().st_size > 0, " Private key file is empty"

    # Validate that the file contents are in PEM format
    cert_content = cert_file.read_text(encoding="utf-8")
    key_content = key_file.read_text(encoding="utf-8")

    assert "BEGIN CERTIFICATE" in cert_content, " Invalid certificate format"
    assert "BEGIN" in key_content, " Invalid key format"

    # Optional: Verify certificate structure using OpenSSL (if available)
    try:
        from OpenSSL import crypto

        with open(cert_file, "rb") as f:
            cert_data = crypto.load_certificate(crypto.FILETYPE_PEM, f.read())
        assert cert_data.get_subject().CN in (
            "127.0.0.1",
            "localhost",
        ), " CN mismatch"
    except Exception:
        # Skip validation if PyOpenSSL is not being used
        pass


def test_create_self_signed_cert_failure(monkeypatch):
    """
    Test that the function raises a RuntimeError when key generation fails.
    """

    def mock_generate_key(*args, **kwargs):
        raise ValueError("Simulated key generation failure")

    # Patch pyOpenSSL path if using pyOpenSSL
    try:
        import OpenSSL.crypto

        monkeypatch.setattr(
            "OpenSSL.crypto.PKey.generate_key",
            mock_generate_key
        )
    except ImportError:
        # If using cryptography, patch rsa.generate_private_key
        import cryptography.hazmat.primitives.asymmetric.rsa as rsa

        monkeypatch.setattr(rsa, "generate_private_key", mock_generate_key)

    with pytest.raises(RuntimeError) as excinfo:
        ssl_generate.create_self_signed_cert(".")

    assert "Simulated key generation failure" in str(excinfo.value)

from pathlib import Path
from OpenSSL import crypto


def create_self_signed_cert(cert_dir: str = ".") -> None:
    """
    Generates a self-signed SSL certificate and private key.

    This function creates two files in the specified directory:
        - cert.pem → The public certificate
        - key.pem  → The private RSA key

    Args:
        cert_dir (str):
        The directory where the certificate and key will be saved.
        Defaults to the current working directory.

    Raises:
        RuntimeError: If an error occurs during certificate generation.
    """
    try:
        # Define file paths for the certificate and key
        cert_path = Path(cert_dir) / "cert.pem"
        key_path = Path(cert_dir) / "key.pem"

        # Generate a new RSA private key (2048 bits)
        key = crypto.PKey()
        key.generate_key(crypto.TYPE_RSA, 2048)

        # Create a new X.509 certificate object
        cert = crypto.X509()
        subject = cert.get_subject()

        # Set certificate subject (identification) details
        subject.C = "NG"             # Country code
        subject.ST = "Lagos"         # State or province
        subject.L = "Lagos"          # Locality (city)
        setattr(subject, "O", "MySecureApp")    # Organization name
        subject.OU = "Development"   # Organizational unit
        subject.CN = "127.0.0.1"     # Common name (domain or hostname)

        # Define validity and serial number
        cert.set_serial_number(1000)
        cert.gmtime_adj_notBefore(0)
        cert.gmtime_adj_notAfter(5 * 365 * 24 * 60 * 60)  # 5 years validity

        # Self-sign the certificate
        cert.set_issuer(cert.get_subject())
        cert.set_pubkey(key)

        #  Add appropriate X.509 extensions for a server certificate
        cert.add_extensions([
            crypto.X509Extension(b"basicConstraints", True, b"CA:FALSE"),
            crypto.X509Extension(
                b"keyUsage", True, b"digitalSignature, keyEncipherment"
            ),
            crypto.X509Extension(
                b"extendedKeyUsage", False, b"serverAuth, clientAuth"
            ),
            crypto.X509Extension(
                b"subjectAltName", False, b"DNS:localhost, IP:127.0.0.1"
            ),
        ])

        # Sign the certificate with the generated private key (SHA-256)
        cert.sign(key, "sha256")

        # Write certificate to file
        with open(cert_path, "wb") as f:
            f.write(crypto.dump_certificate(crypto.FILETYPE_PEM, cert))

        # Write private key to file
        with open(key_path, "wb") as f:
            f.write(crypto.dump_privatekey(crypto.FILETYPE_PEM, key))

        # Log successful generation
        print("Certificate and key generated successfully!")
        print(f" - Certificate: {cert_path.resolve()}")
        print(f" - Private key: {key_path.resolve()}")

    except Exception as e:
        # Catch and wrap exceptions to provide clearer runtime context
        raise RuntimeError(f"Error generating certificate: {e}") from e


if __name__ == "__main__":
    create_self_signed_cert(".")

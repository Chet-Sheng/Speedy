Useful Images:
- https://jupyter-docker-stacks.readthedocs.io/en/latest/using/selecting.html#jupyter-pytorch-notebook

Attach VSCode to running container"
- `Cmd+Shift+P`
- Dev Containers: Attach to Running Container...

```bash
brew install openssl
openssl req -x509 -newkey rsa:4096 -keyout key.pem -out cert.pem -days 365 -nodes
```
- `openssl req`:
    This tells OpenSSL to run the certificate request and certificate generating utility.

- `-x509`:
    This instructs OpenSSL to output a self-signed certificate instead of a certificate signing request (CSR).

- `-newkey rsa:4096`
    This creates a new certificate along with a new RSA private key with a key size of 4096 bits.

- `-keyout key.pem`
    The new private key is written to the file key.pem.

- `-out cert.pem`
    The self-signed certificate is generated and written to cert.pem.

- `-days 365`:
    The certificate will be valid for 365 days.

- `-nodes`:
    This tells OpenSSL not to encrypt the private key (i.e., "no DES" encryption).
    Note: Without this option, you’d be prompted for a passphrase, and the key would be encrypted.

export REQUESTS_CA_BUNDLE="cert.pem" SSL_CERT_FILE="cert.pem"

```bash
docker pull --platform linux/amd64 quay.io/jupyter/pytorch-notebook:cuda12-notebook-7.4.0

docker run -it --rm -p 8888:8888 quay.io/jupyter/pytorch-notebook:cuda12-notebook-7.4.0

# volume mount:
docker run -it --rm -p 8888:8888 -v "${PWD}":/home/jovyan/work quay.io/jupyter/pytorch-notebook:cuda12-notebook-7.4.0
```
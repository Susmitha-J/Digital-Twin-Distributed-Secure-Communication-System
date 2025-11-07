#!/bin/bash
set -e

# ==========================
# 1. Create directories
# ==========================
mkdir -p certs/ca certs/servers certs/clients

# ==========================
# 2. Create Root CA
# ==========================
echo "[*] Creating Root CA..."
openssl genrsa -out certs/ca/ca.key 4096
openssl req -x509 -new -nodes -key certs/ca/ca.key -sha256 -days 3650 \
    -out certs/ca/ca.crt -subj "//CN=DigitalTwin-CA"

# ==========================
# 3. Function to create server certs
# ==========================
create_cert() {
    local name=$1
    echo "[*] Creating certificate for $name..."
    openssl genrsa -out "certs/servers/$name.key" 2048
    openssl req -new -key "certs/servers/$name.key" -out "certs/servers/$name.csr" -subj "//CN=$name-Server"
    openssl x509 -req -in "certs/servers/$name.csr" -CA "certs/ca/ca.crt" -CAkey "certs/ca/ca.key" \
        -CAcreateserial -out "certs/servers/$name.crt" -days 825 -sha256
}

# ==========================
# 4. Create certs for all protocols
# ==========================
for proto in https mqtt amqp opcua coap grpc; do
    create_cert "$proto"
done

# ==========================
# 5. Create client cert
# ==========================
echo "[*] Creating Client certificate..."
openssl genrsa -out certs/clients/client.key 2048
openssl req -new -key certs/clients/client.key -out certs/clients/client.csr -subj "//CN=Client"
openssl x509 -req -in certs/clients/client.csr -CA certs/ca/ca.crt -CAkey certs/ca/ca.key \
    -CAcreateserial -out certs/clients/client.crt -days 825 -sha256

# ==========================
# 6. Generate PEM bundles for protocols needing them
# ==========================
for proto in grpc opcua; do
    cat "certs/servers/$proto.crt" "certs/servers/$proto.key" > "certs/servers/$proto.pem"
    echo "[*] Created PEM bundle for $proto"
done

echo ""
echo "✅ Certificates generated successfully!"
echo "📂 Check the certs/ directory for outputs:"
echo "   - certs/ca/ca.crt (Root CA)"
echo "   - certs/servers/*.crt and *.key (per protocol)"
echo "   - certs/clients/client.crt and client.key"

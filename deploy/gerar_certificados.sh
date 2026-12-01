#!/usr/bin/env bash
# Gera os certificados HTTPS da API em <projeto>/certs:
#   ca.crt / ca.key             -> autoridade certificadora (CA) própria; o ca.crt vai para os clientes
#   servidor.crt / servidor.key -> certificado do servidor, assinado pela CA (usado pelo uvicorn)
#
# Uso:
#   deploy/gerar_certificados.sh [IP ou nome extra ...]
#   DIAS=36500 deploy/gerar_certificados.sh 192.168.0.50 transcricao.empresa.local
#
# Já entram automaticamente: localhost, 127.0.0.1, o hostname da máquina e os IPs dela.
# Rodar de novo (ex.: para incluir um IP novo) gera outro certificado do servidor, mantendo os
# extras já usados antes (ficam em certs/extras.txt) e REAPROVEITANDO a CA: os clientes não
# precisam receber um ca.crt novo.
set -euo pipefail

DIAS="${DIAS:-10950}"  # 30 anos
PASTA="$(cd "$(dirname "$0")/.." && pwd)/certs"

command -v openssl >/dev/null || { echo "openssl não encontrado (sudo apt install openssl)"; exit 1; }

mkdir -p "$PASTA"
chmod 700 "$PASTA"
cd "$PASTA"
umask 077

# ---- Nomes e IPs do certificado (SAN) ----
nomes=(localhost "$(hostname)")
ips=(127.0.0.1)
for ip in $(hostname -I 2>/dev/null || true); do
    [[ "$ip" == *%* ]] || ips+=("$ip")  # ignora IPv6 link-local
done
# Extras de execuções anteriores são lembrados em extras.txt (rodar de novo só acrescenta)
touch extras.txt
for extra in "$@"; do grep -qxF -- "$extra" extras.txt || echo "$extra" >> extras.txt; done
while read -r extra; do
    [[ -n "$extra" ]] || continue
    if [[ "$extra" =~ ^[0-9.]+$ || "$extra" == *:* ]]; then ips+=("$extra"); else nomes+=("$extra"); fi
done < extras.txt
san=""
for n in $(printf '%s\n' "${nomes[@]}" | sort -u); do san+="DNS:$n,"; done
for i in $(printf '%s\n' "${ips[@]}" | sort -u); do san+="IP:$i,"; done
san="${san%,}"

# ---- CA (criada uma única vez) ----
if [[ -f ca.key && -f ca.crt ]]; then
    echo "Reaproveitando a CA existente: $PASTA/ca.crt"
else
    echo "Criando a CA (validade: $DIAS dias)..."
    openssl req -x509 -new -newkey rsa:4096 -nodes -sha256 -days "$DIAS" \
        -keyout ca.key -out ca.crt \
        -subj "/CN=Transcricao CA local" \
        -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
        -addext "keyUsage=critical,keyCertSign,cRLSign" \
        -addext "subjectKeyIdentifier=hash" 2>/dev/null
fi

# ---- Certificado do servidor ----
echo "Criando o certificado do servidor (validade: $DIAS dias)..."
cat > servidor.ext <<EOF
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid
subjectAltName=$san
EOF
openssl req -new -newkey rsa:2048 -nodes -sha256 \
    -keyout servidor.key -out servidor.csr -subj "/CN=$(hostname)" 2>/dev/null
openssl x509 -req -in servidor.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
    -out servidor.crt -days "$DIAS" -sha256 -extfile servidor.ext 2>/dev/null
rm -f servidor.csr servidor.ext

chmod 600 ./*.key
chmod 644 ./*.crt

echo
echo "Certificados em $PASTA"
echo "  Válido para: $san"
echo "  $(openssl x509 -in servidor.crt -noout -enddate | sed 's/notAfter=/Expira em: /')"
echo
echo "Distribua APENAS o ca.crt aos clientes. Nunca copie ca.key nem servidor.key."
echo "Reinicie o serviço para usar o certificado novo: sudo systemctl restart transcricao"

#!/usr/bin/env bash
# Run both services on loopback. The certificate is trusted only by this client.
set -euo pipefail
cd "$(dirname "$0")"
if [[ -x .venv/bin/python ]]; then
    export PATH="$PWD/.venv/bin:$PATH"
fi
umask 077
mkdir -p .cam
if [[ ! -s .cam/local.key ]] || ! openssl x509 -checkend 86400 -noout -in .cam/local.crt >/dev/null 2>&1; then
    openssl req -x509 -newkey rsa:2048 -nodes -days 60 -subj '/CN=localhost' \
        -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1' \
        -keyout .cam/local.key -out .cam/local.crt
fi
export CREDITPILOT_API_KEY="$(openssl rand -hex 32)"
export CREDITPILOT_CA="$PWD/.cam/local.crt"
export CREDITPILOT_API_URL="https://127.0.0.1:8000"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 \
    --ssl-keyfile .cam/local.key --ssl-certfile .cam/local.crt --no-access-log &
backend=$!
trap 'kill "$backend" 2>/dev/null || true' EXIT
echo 'CreditPilot local UI: https://127.0.0.1:8501'
openssl x509 -in .cam/local.crt -noout -fingerprint -sha256
python -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 \
    --server.sslCertFile .cam/local.crt --server.sslKeyFile .cam/local.key \
    --server.headless true --browser.gatherUsageStats false

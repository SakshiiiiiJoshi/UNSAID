#!/usr/bin/env fish
# Start an ephemeral Cloudflare Quick Tunnel pointing to http://127.0.0.1:8000.
# Never modifies Vercel production environment variables automatically.

set -l script_dir (dirname (status --current-filename))
set -l repo_root (realpath "$script_dir/..")
set -l runtime_dir "$repo_root/.cache/demo"
set -l pid_file "$runtime_dir/tunnel.pid"
set -l log_file "$runtime_dir/tunnel.log"
set -l url_file "$runtime_dir/tunnel.url"

mkdir -p "$runtime_dir"

if not command -v cloudflared >/dev/null 2>&1
    echo "[error] cloudflared not found. Install it before starting the tunnel."
    exit 1
end

if not curl -fsS --max-time 2 http://127.0.0.1:8000/health >/dev/null 2>&1
    echo "[error] FastAPI backend is not responding on http://127.0.0.1:8000/health."
    echo "        Run ./scripts/start-backend.fish first."
    exit 1
end

if test -f "$pid_file"
    set -l existing_pid (cat "$pid_file")
    if test -n "$existing_pid"; and kill -0 "$existing_pid" 2>/dev/null
        echo "[info] Cloudflared tunnel already running (PID $existing_pid)."
        if test -f "$url_file"
            echo "       URL: "(cat "$url_file")
        end
        exit 0
    end
end

rm -f "$url_file"
cloudflared tunnel --url http://127.0.0.1:8000 >"$log_file" 2>&1 &
set -l cf_pid $last_pid
echo "$cf_pid" >"$pid_file"

set -l tunnel_url ""
for i in (seq 1 30)
    set -l found (grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$log_file" | head -n 1)
    if test -n "$found"
        set tunnel_url "$found"
        break
    end
    sleep 0.5
end

if test -z "$tunnel_url"
    echo "[error] Timed out waiting for trycloudflare.com URL. Check $log_file."
    exit 1
end

echo "$tunnel_url" >"$url_file"
echo "[ok] Cloudflare Quick Tunnel created (PID $cf_pid): $tunnel_url"
echo "[info] Waiting briefly for DNS propagation and verifying /health..."

set -l verified 0
for attempt in (seq 1 8)
    sleep 2
    if curl -fsS --max-time 6 "$tunnel_url/health" >/dev/null 2>&1
        set verified 1
        break
    end
end

if test $verified -eq 1
    echo "[ok] Tunnel verified over HTTPS: $tunnel_url/health returned 200 OK."
else
    echo "[warn] Tunnel registered, but HTTPS check did not complete yet. Retry: curl -i $tunnel_url/health"
end

echo ""
echo "Next manual steps when ready to point Vercel to this temporary URL:"
echo "  1. Update BACKEND_INTERNAL_URL in Vercel Production (and keep NEXT_PUBLIC_DISABLE_SSE=true):"
echo "     echo '$tunnel_url' | pnpx vercel env add BACKEND_INTERNAL_URL production --cwd frontend --force"
echo "  2. Redeploy Vercel production:"
echo "     pnpx vercel deploy frontend --prod --yes"

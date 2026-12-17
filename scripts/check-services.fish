#!/usr/bin/env fish
# Inspect local UNSAID services and optional demo tunnel health.

set -l script_dir (dirname (status --current-filename))
set -l repo_root (realpath "$script_dir/..")
set -l runtime_dir "$repo_root/.cache/demo"

echo "=== UNSAID Service Health ==="

if ss -ltn | grep -q ':5432 '
    echo "[ok] PostgreSQL listening on port 5432"
else
    echo "[down] PostgreSQL not listening on port 5432"
end

if curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1
    echo "[ok] Ollama reachable at http://127.0.0.1:11434"
else
    echo "[down] Ollama not reachable at http://127.0.0.1:11434"
end

set -l health_json (curl -fsS --max-time 3 http://127.0.0.1:8000/health 2>/dev/null)
if test $status -eq 0
    echo "[ok] FastAPI reachable at http://127.0.0.1:8000 -> $health_json"
else
    echo "[down] FastAPI not reachable at http://127.0.0.1:8000"
end

if test -f "$runtime_dir/tunnel.pid"
    set -l cf_pid (cat "$runtime_dir/tunnel.pid")
    if test -n "$cf_pid"; and kill -0 "$cf_pid" 2>/dev/null
        set -l t_url (cat "$runtime_dir/tunnel.url" 2>/dev/null)
        echo "[ok] Cloudflared PID $cf_pid running ($t_url)"
        if test -n "$t_url"
            if curl -fsS --max-time 5 "$t_url/health" >/dev/null 2>&1
                echo "[ok] Public tunnel /health reachable: $t_url/health"
            else
                echo "[warn] Public tunnel DNS/HTTPS check failed for $t_url/health"
            end
        end
    else
        echo "[down] Cloudflared PID file exists ($cf_pid) but process is stopped"
    end
else if pgrep -af '[c]loudflared' >/dev/null 2>&1
    echo "[info] Cloudflared running outside script tracking:"
    pgrep -af '[c]loudflared'
else
    echo "[down] Cloudflared tunnel is not running"
end

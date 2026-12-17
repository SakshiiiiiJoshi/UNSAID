#!/usr/bin/env fish
# Start UNSAID FastAPI backend cleanly on 127.0.0.1:8000 for local or demo use.
# Does not expose PostgreSQL (5432) or Ollama (11434) publicly.

set -l script_dir (dirname (status --current-filename))
set -l repo_root (realpath "$script_dir/..")
set -l backend_dir "$repo_root/backend"
set -l runtime_dir "$repo_root/.cache/demo"
set -l pid_file "$runtime_dir/backend.pid"
set -l log_file "$runtime_dir/backend.log"

mkdir -p "$runtime_dir"

if not test -f "$backend_dir/.env"
    echo "[error] Missing $backend_dir/.env — copy backend/.env.example and set SECRET_KEY first."
    exit 1
end

if not test -x "$backend_dir/venv/bin/uvicorn"
    echo "[error] Missing $backend_dir/venv/bin/uvicorn — set up backend/venv first."
    exit 1
end

# 1. Check PostgreSQL readiness
if not ss -ltn | grep -q ':5432 '
    echo "[error] PostgreSQL does not appear to be listening on port 5432."
    echo "        Start it with: sudo systemctl start postgresql"
    exit 1
end
echo "[ok] PostgreSQL is listening on port 5432."

# 2. Check optional local Ollama status
if curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1
    echo "[ok] Ollama is reachable on http://127.0.0.1:11434."
else
    echo "[warn] Ollama is not reachable on http://127.0.0.1:11434 (cloud providers or safe fallback will be used)."
end

# 3. Avoid duplicate backend instance
if test -f "$pid_file"
    set -l existing_pid (cat "$pid_file")
    if test -n "$existing_pid"; and kill -0 "$existing_pid" 2>/dev/null
        echo "[info] UNSAID backend is already running (PID $existing_pid)."
        exit 0
    end
end

if curl -fsS --max-time 2 http://127.0.0.1:8000/health >/dev/null 2>&1
    echo "[warn] Port 8000 already responds to /health outside script PID tracking."
    exit 0
end

# 4. Launch uvicorn bound strictly to localhost
pushd "$backend_dir" >/dev/null
"$backend_dir/venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000 >"$log_file" 2>&1 &
set -l uv_pid $last_pid
popd >/dev/null

echo "$uv_pid" >"$pid_file"

# 5. Wait for /health
for i in (seq 1 20)
    if curl -fsS --max-time 2 http://127.0.0.1:8000/health >/dev/null 2>&1
        echo "[ok] FastAPI backend running on http://127.0.0.1:8000 (PID $uv_pid)"
        echo "     Log: $log_file"
        exit 0
    end
    sleep 0.5
end

echo "[error] FastAPI did not respond at http://127.0.0.1:8000/health within 10s. Check $log_file."
exit 1

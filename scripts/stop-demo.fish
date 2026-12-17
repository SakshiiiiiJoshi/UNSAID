#!/usr/bin/env fish
# Safely stop only UNSAID backend and Cloudflared processes started by these scripts.
# Leaves system PostgreSQL and Ollama services untouched.

set -l script_dir (dirname (status --current-filename))
set -l repo_root (realpath "$script_dir/..")
set -l runtime_dir "$repo_root/.cache/demo"

function _stop_pid_file --argument-names label file_path
    if not test -f "$file_path"
        echo "[info] $label PID file not found; nothing started by script."
        return
    end
    set -l target_pid (cat "$file_path")
    if test -n "$target_pid"; and kill -0 "$target_pid" 2>/dev/null
        kill "$target_pid" 2>/dev/null
        sleep 0.5
        if kill -0 "$target_pid" 2>/dev/null
            kill -KILL "$target_pid" 2>/dev/null
        end
        echo "[ok] Stopped $label (PID $target_pid)."
    else
        echo "[info] $label (PID $target_pid) was already stopped."
    end
    rm -f "$file_path"
end

_stop_pid_file "Cloudflared tunnel" "$runtime_dir/tunnel.pid"
rm -f "$runtime_dir/tunnel.url"
_stop_pid_file "FastAPI backend" "$runtime_dir/backend.pid"

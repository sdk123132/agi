#!/bin/bash
# Stop the CPU/RAM-only auxiliary services, but keep them fully restorable:
# every unit is stopped AND disabled (not masked, not removed), current state is
# written to results/, and a restore script is generated next to it.
set -u
cd /home/debian/curiosity_v03/v013check

SERVICES="ac922-qqvm-tunnel ac922-qqbridge llm-gateway ac922-novnc ac922-qqvm"
STATE=results/ac922_aux_services_state.txt
RESTORE=results/restore_ac922_aux_services.sh

: > "$STATE"
for s in $SERVICES; do
  echo "$s active=$(systemctl is-active "$s") enabled=$(systemctl is-enabled "$s" 2>/dev/null)" >> "$STATE"
done
echo "== recorded =="
cat "$STATE"

# stop dependants first, the VM last
for s in $SERVICES; do
  sudo systemctl stop "$s" 2>&1 | tail -1
  sudo systemctl disable "$s" 2>&1 | tail -1
done

cat > "$RESTORE" <<'EOF'
#!/bin/bash
# restore the auxiliary services exactly as they were before 2026-11-05
set -u
for s in ac922-qqvm ac922-novnc llm-gateway ac922-qqbridge ac922-qqvm-tunnel; do
  sudo systemctl enable "$s" 2>/dev/null
  sudo systemctl start "$s"
  printf '%-22s active=%s\n' "$s" "$(systemctl is-active "$s")"
done
EOF
chmod +x "$RESTORE"

sleep 3
echo "== after =="
for s in $SERVICES; do
  printf '%-22s active=%-9s enabled=%s\n' "$s" "$(systemctl is-active "$s")" "$(systemctl is-enabled "$s" 2>/dev/null)"
done
echo "== machine =="
uptime
free -g | sed -n 2p
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader | tr '\n' ' '; echo
echo "== my run (must be untouched) =="
tail -n 1 results/l2real_exhaustive_progress.log

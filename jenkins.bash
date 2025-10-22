#!/bin/bash

# --- Load root environment (same as manual run) ---
source /root/.bash_profile 2>/dev/null || true
source /etc/profile 2>/dev/null || true

echo "[DEBUG] ENV:"
echo "JAVA_HOME=$JAVA_HOME"
echo "PATH=$PATH"
java -version
echo "----------------------"

CATALINA_BASE="/opt/tomcat_test"
SHUTDOWN="$CATALINA_BASE/bin/shutdown.sh"
STARTUP="$CATALINA_BASE/bin/startup.sh"

STATUS="success"

echo "[INFO] Shutdown Tomcat..."
bash "$SHUTDOWN" || true
sleep 5

PID=$(ps -ef | grep java | grep "catalina.base=${CATALINA_BASE}" | awk '{print $2}' || true)
if [ -n "$PID" ]; then
  echo "[WARN] Kill PID=$PID"
  kill "$PID" || true
  sleep 3
  PID2=$(ps -ef | grep java | grep "catalina.base=${CATALINA_BASE}" | awk '{print $2}' || true)
  if [ -n "$PID2" ]; then
    echo "[ERROR] Force kill PID=$PID2"
    kill -9 "$PID2" || true
  fi
else
  echo "[INFO] No Tomcat process running."
fi

echo "[INFO] Startup Tomcat..."

# --- ĐÂY LÀ DÒNG QUAN TRỌNG ---
export BUILD_ID=dontKillMe 
# -----------------------------

bash "$STARTUP" || STATUS="fail"
sleep 5

PID3=$(ps -ef | grep java | grep "catalina.base=${CATALINA_BASE}" | awk '{print $2}' || true)
if [ -z "$PID3" ]; then
  echo "[ERROR] Tomcat did NOT stay running!"
  STATUS="fail"
else
  echo "[INFO] Tomcat started with PID=$PID3"
fi

sleep 5

# --- Telegram Notify ---
if [ "$STATUS" = "success" ]; then
  MSG="✅ Restart Server THÀNH CÔNG!"
else
  MSG="❌ Restart Server THẤT BẠI! Xem Jenkins log."
fi

curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
  -d chat_id="${TELEGRAM_CHAT_ID}" \
  -d text="$MSG" \
  -d parse_mode=Markdown 

exit 0
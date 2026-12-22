#!/bin/sh
# Что увидит гость, когда падает соседний сервис. Запуск: sh load/failover.sh (около 70 секунд)
page() { printf 'http://localhost:8088/p/00000000-0000-0000-0000-%012x' "$1"; }
ask() {
  curl -s -o /tmp/stand-page.html -D /tmp/stand-head.txt -w "$1: код %{http_code}, %{time_total} с" "$2"
  printf ', кэш %s, комментарии %s\n' "$(tr -d '\r' </tmp/stand-head.txt | awk 'tolower($1)=="x-cache:"{print $2}')" \
    "$(grep -oE 'data-comments="[a-z]*"|временно недоступна' /tmp/stand-page.html | head -1)"
}
seed=$(( $(date +%s) % 2000 + 100 ))
curl -s -o /dev/null "$(page $seed)"
echo "Прогрели одну страницу, ждём 61 секунду, пока копия устареет"
docker compose stop -t 1 comments >/dev/null 2>&1
ask "Сервис комментариев остановлен, новая страница " "$(page $((seed + 1)))"
docker compose start comments >/dev/null 2>&1
sleep 60
docker compose stop -t 1 api >/dev/null 2>&1
ask "FastAPI остановлен, страница с устаревшей копией" "$(page $seed)"
ask "FastAPI остановлен, страницы в кэше нет         " "$(page $((seed + 2)))"
docker compose start api >/dev/null 2>&1; sleep 3
ask "FastAPI вернулся, та же страница                " "$(page $((seed + 2)))"
rm -f /tmp/stand-page.html /tmp/stand-head.txt

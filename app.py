# -*- coding: utf-8 -*-
# Stacja pogodowa Poznań — wersja przygotowana specjalnie dla Vercel.
# Bez wątków działających w tle i bez uruchamiania własnego serwera.

import json
import os
import urllib.request
from datetime import datetime

from flask import Flask, Response, send_from_directory

app = Flask(__name__)

WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=52.4064&longitude=16.9252"
    "&current=temperature_2m,relative_humidity_2m,apparent_temperature,"
    "precipitation,pressure_msl,wind_speed_10m,wind_direction_10m,"
    "dew_point_2m,weather_code,is_day"
    "&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset"
    "&timezone=Europe%2FWarsaw&forecast_days=4"
)

AIR_URL = (
    "https://air-quality-api.open-meteo.com/v1/air-quality"
    "?latitude=52.4064&longitude=16.9252"
    "&current=european_aqi,pm2_5,pm10,uv_index"
    "&timezone=Europe%2FWarsaw"
)

DAYS = [
    "poniedziałek", "wtorek", "środa",
    "czwartek", "piątek", "sobota", "niedziela"
]


def get_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def number(value):
    try:
        return ("%.1f" % float(value)).replace(".", ",")
    except (TypeError, ValueError):
        return "--"


def description(code):
    if code == 0:
        return "Bezchmurnie"
    if code == 1:
        return "Przeważnie pogodnie"
    if code == 2:
        return "Częściowe zachmurzenie"
    if code == 3:
        return "Pochmurno"
    if code in (45, 48):
        return "Mgła"
    if 51 <= code <= 57:
        return "Mżawka"
    if 61 <= code <= 67:
        return "Deszcz"
    if 71 <= code <= 77:
        return "Śnieg"
    if 80 <= code <= 82:
        return "Przelotny deszcz"
    if code in (85, 86):
        return "Przelotny śnieg"
    if code >= 95:
        return "Burza"
    return "Zmienna pogoda"


def icon_name(code, is_day=1):
    if code == 0:
        return "sun.png" if is_day else "moon.png"
    if code in (1, 2):
        return "partly.png"
    if code == 3:
        return "cloud.png"
    if code in (45, 48):
        return "fog.png"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "rain.png"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow.png"
    if code >= 95:
        return "storm.png"
    return "partly.png"


def wind_name(degrees):
    names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    try:
        return names[int((float(degrees) + 22.5) // 45) % 8]
    except (TypeError, ValueError):
        return "--"


def air_description(value):
    if value is None:
        return "brak danych"
    if value <= 20:
        return "dobra"
    if value <= 40:
        return "umiarkowana"
    if value <= 60:
        return "średnia"
    if value <= 80:
        return "zła"
    if value <= 100:
        return "bardzo zła"
    return "skrajnie zła"


def fallback_data():
    return {
        "icon": "partly.png",
        "description": "Brak połączenia z danymi",
        "temperature": "--",
        "apparent": "--",
        "humidity": "--",
        "pressure": "--",
        "precipitation": "--",
        "wind_speed": "--",
        "wind_direction": "--",
        "wind_name": "--",
        "dew_point": "--",
        "uv_now": "--",
        "sunrise": "--:--",
        "sunset": "--:--",
        "aqi": "--",
        "aqi_desc": "brak danych",
        "pm25": "--",
        "pm10": "--",
        "forecast": [],
        "updated": datetime.now().strftime("%H:%M"),
    }


def fetch_data():
    data = fallback_data()

    try:
        weather = get_json(WEATHER_URL)
        air = get_json(AIR_URL)

        current = weather["current"]
        daily = weather["daily"]
        air_current = air.get("current", {})

        code = int(current.get("weather_code", 0))
        aqi = air_current.get("european_aqi")

        forecast = []
        for index in range(1, min(4, len(daily.get("time", [])))):
            forecast_date = datetime.strptime(daily["time"][index], "%Y-%m-%d")
            forecast_code = int(daily["weather_code"][index])
            forecast.append({
                "day": DAYS[forecast_date.weekday()],
                "icon": icon_name(forecast_code, 1),
                "temp": "%s/%s °C" % (
                    number(daily["temperature_2m_min"][index]),
                    number(daily["temperature_2m_max"][index]),
                ),
            })

        direction = current.get("wind_direction_10m")

        data.update({
            "icon": icon_name(code, current.get("is_day", 1)),
            "description": description(code),
            "temperature": number(current.get("temperature_2m")),
            "apparent": number(current.get("apparent_temperature")),
            "humidity": int(round(current.get("relative_humidity_2m", 0))),
            "pressure": number(current.get("pressure_msl")),
            "precipitation": number(current.get("precipitation")),
            "wind_speed": number(current.get("wind_speed_10m")),
            "wind_direction": int(round(direction)) if direction is not None else "--",
            "wind_name": wind_name(direction),
            "dew_point": number(current.get("dew_point_2m")),
            "uv_now": number(air_current.get("uv_index")),
            "sunrise": daily.get("sunrise", ["--:--"])[0][-5:],
            "sunset": daily.get("sunset", ["--:--"])[0][-5:],
            "aqi": int(round(aqi)) if aqi is not None else "--",
            "aqi_desc": air_description(aqi),
            "pm25": number(air_current.get("pm2_5")),
            "pm10": number(air_current.get("pm10")),
            "forecast": forecast,
            "updated": datetime.now().strftime("%H:%M"),
        })
    except Exception as error:
        print("Błąd pobierania danych:", repr(error))

    return data


def make_page(data):
    forecast_html = ""
    for item in data["forecast"]:
        forecast_html += (
            '<td class="forecast">'
            '<div class="fday">{day}</div>'
            '<img class="ficon" src="/icon/{icon}">'
            '<div class="ftemp">{temp}</div>'
            "</td>"
        ).format(**item)

    if not forecast_html:
        forecast_html = '<td class="forecast">Brak danych prognozy</td>'

    now = datetime.now()

    html = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=1280,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>Stacja pogodowa Poznań</title>
<style>
html,body{margin:0;width:1280px;height:800px;overflow:hidden;background:#07131d;color:#fff;font-family:Arial,sans-serif}
*{box-sizing:border-box}
body{padding:2px}
.header{height:108px;position:relative}
.clock{position:absolute;left:8px;top:0;font-size:94px;font-weight:bold;line-height:102px}
.hr{position:absolute;right:10px;top:0;text-align:right}
.date{font-size:40px;font-weight:bold;line-height:42px}
.weekday{font-size:36px;font-weight:bold;line-height:38px}
.city{font-size:22px;color:#9dc5df}
.main{width:100%;height:172px;border-spacing:4px;table-layout:fixed}
.panel{background:#132737;border:1px solid #38556b;border-radius:8px;text-align:center;vertical-align:middle}
.label{font-size:19px;color:#afc1ce}
.bigicon{width:110px;height:78px}
.desc{font-size:23px;font-weight:bold}
.big{font-size:72px;font-weight:bold;line-height:1}
.sub{font-size:23px;margin-top:4px}
.air{font-size:22px;line-height:1.28;font-weight:bold}
.middle{width:100%;height:244px;border-spacing:4px;table-layout:fixed}
.tile{background:#132737;border:1px solid #38556b;border-radius:7px;text-align:center;vertical-align:middle}
.val{font-size:31px;font-weight:bold;line-height:1.18}
.ftitle{height:22px;font-size:17px;font-weight:bold;padding:1px 5px}
.ftable{width:100%;height:146px;border-spacing:3px;table-layout:fixed}
.forecast{background:#132737;border:1px solid #38556b;border-radius:7px;text-align:center;vertical-align:middle}
.fday{font-size:18px;font-weight:bold}
.ficon{width:54px;height:38px}
.ftemp{font-size:23px;font-weight:bold}
.status{position:absolute;left:7px;bottom:2px;font-size:10px;color:#b5c4ce}
</style>
<script>
function two(n){return n<10?"0"+n:n}
function tick(){
  var t=new Date();
  document.getElementById("clock").innerHTML=
    two(t.getHours())+":"+two(t.getMinutes())+":"+two(t.getSeconds());
}
window.onload=function(){
  tick();
  setInterval(tick,1000);
  setTimeout(function(){
    window.location.replace("/?t="+new Date().getTime());
  },600000);
}
</script>
</head>
<body>
<div class="header">
  <div id="clock" class="clock">00:00:00</div>
  <div class="hr">
    <div class="date">__DATE__</div>
    <div class="weekday">__WEEKDAY__</div>
    <div class="city">Poznań</div>
  </div>
</div>
<table class="main"><tr>
<td class="panel"><img class="bigicon" src="/icon/__ICON__"><div class="desc">__DESC__</div></td>
<td class="panel"><div class="label">TEMPERATURA</div><div class="big">__TEMP__ °C</div><div class="sub">Odczuwalna: __APP__ °C</div></td>
<td class="panel"><div class="label">JAKOŚĆ POWIETRZA</div><div class="air">AQI __AQI__ — __AQIDESC__</div><div class="air">PM2.5: __PM25__</div><div class="air">PM10: __PM10__</div></td>
</tr></table>
<table class="middle">
<tr>
<td class="tile"><div class="label">Wilgotność</div><div class="val">__HUM__ %</div></td>
<td class="tile"><div class="label">Ciśnienie</div><div class="val">__PRESS__ hPa</div></td>
<td class="tile"><div class="label">Opady</div><div class="val">__RAIN__ mm</div></td>
<td class="tile"><div class="label">UV teraz</div><div class="val">__UV__</div></td>
</tr>
<tr>
<td class="tile"><div class="label">Wiatr i kierunek</div><div class="val">__WIND__ km/h</div><div class="val">__WDIR__</div></td>
<td class="tile"><div class="label">Punkt rosy</div><div class="val">__DEW__ °C</div></td>
<td class="tile"><div class="label">Wschód / zachód</div><div class="val">__SUN__</div></td>
<td class="tile"><div class="label">Aktualizacja</div><div class="val">__UPDATED__</div></td>
</tr>
</table>
<div class="ftitle">PROGNOZA NA 3 KOLEJNE DNI</div>
<table class="ftable"><tr>__FORECAST__</tr></table>
<div class="status">Dane pobierane przy odświeżeniu strony co 10 minut</div>
</body>
</html>"""

    replacements = {
        "__DATE__": now.strftime("%d.%m.%Y"),
        "__WEEKDAY__": DAYS[now.weekday()],
        "__ICON__": data["icon"],
        "__DESC__": data["description"],
        "__TEMP__": data["temperature"],
        "__APP__": data["apparent"],
        "__AQI__": data["aqi"],
        "__AQIDESC__": data["aqi_desc"],
        "__PM25__": data["pm25"],
        "__PM10__": data["pm10"],
        "__HUM__": data["humidity"],
        "__PRESS__": data["pressure"],
        "__RAIN__": data["precipitation"],
        "__UV__": data["uv_now"],
        "__WIND__": data["wind_speed"],
        "__WDIR__": "%s %s°" % (data["wind_name"], data["wind_direction"]),
        "__DEW__": data["dew_point"],
        "__SUN__": "%s / %s" % (data["sunrise"], data["sunset"]),
        "__UPDATED__": data["updated"],
        "__FORECAST__": forecast_html,
    }

    for key, value in replacements.items():
        html = html.replace(key, str(value))

    return html


@app.route("/")
@app.route("/index.html")
def index():
    data = fetch_data()
    return Response(
        make_page(data),
        content_type="text/html; charset=utf-8",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.route("/icon/<filename>")
def icon_file(filename):
    allowed = {
        "sun.png", "moon.png", "partly.png", "cloud.png",
        "fog.png", "rain.png", "snow.png", "storm.png"
    }
    if filename not in allowed:
        return Response("Nie znaleziono", status=404)

    project_directory = os.path.dirname(os.path.abspath(__file__))
    return send_from_directory(project_directory, filename)


@app.route("/health")
def health():
    return {"status": "ok"}

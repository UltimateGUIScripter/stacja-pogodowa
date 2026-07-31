# -*- coding: utf-8 -*-
"""Chmurowa wersja stacji pogodowej GT-N8010.
Oryginalna wersja laptopowa pozostaje bez zmian.
"""
import json
import os
import threading
import time
import urllib.request
from datetime import datetime

from flask import Flask, Response, send_from_directory

app = Flask(__name__)
LOCK = threading.Lock()
DATA = {"ok": False}
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

def get_json(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req,timeout=20).read().decode("utf-8"))

def f1(v):
    try:return ("%.1f"%float(v)).replace(".",",")
    except:return "--"

def desc(c):
    if c==0:return "Bezchmurnie"
    if c==1:return "Przeważnie pogodnie"
    if c==2:return "Częściowe zachmurzenie"
    if c==3:return "Pochmurno"
    if c in (45,48):return "Mgła"
    if 51<=c<=57:return "Mżawka"
    if 61<=c<=67:return "Deszcz"
    if 71<=c<=77:return "Śnieg"
    if 80<=c<=82:return "Przelotny deszcz"
    if c in (85,86):return "Przelotny śnieg"
    if c>=95:return "Burza"
    return "Zmienna pogoda"

def icon(c,is_day=1):
    if c==0:return "sun.png" if is_day else "moon.png"
    if c in (1,2):return "partly.png"
    if c==3:return "cloud.png"
    if c in (45,48):return "fog.png"
    if 51<=c<=67 or 80<=c<=82:return "rain.png"
    if 71<=c<=77 or c in (85,86):return "snow.png"
    if c>=95:return "storm.png"
    return "partly.png"

def wind_name(deg):
    names=["N","NE","E","SE","S","SW","W","NW"]
    return names[int((float(deg)+22.5)//45)%8]

def aqi_desc(v):
    if v is None:return "brak danych"
    if v<=20:return "dobra"
    if v<=40:return "umiarkowana"
    if v<=60:return "średnia"
    if v<=80:return "zła"
    if v<=100:return "bardzo zła"
    return "skrajnie zła"

def fetch():
    global DATA
    wu=("https://api.open-meteo.com/v1/forecast?latitude=52.4064&longitude=16.9252"
        "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,"
        "pressure_msl,wind_speed_10m,wind_direction_10m,dew_point_2m,weather_code,is_day"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset"
        "&timezone=Europe%2FWarsaw&forecast_days=4")
    au=("https://air-quality-api.open-meteo.com/v1/air-quality?latitude=52.4064&longitude=16.9252"
        "&current=european_aqi,pm2_5,pm10,uv_index&timezone=Europe%2FWarsaw")
    try:
        w=get_json(wu); a=get_json(au)
        c=w["current"]; d=w["daily"]; aq=a["current"]
        days=["poniedziałek","wtorek","środa","czwartek","piątek","sobota","niedziela"]
        forecast=[]
        for i in range(1,4):
            dt=datetime.strptime(d["time"][i],"%Y-%m-%d")
            code=int(d["weather_code"][i])
            forecast.append({
                "day":days[dt.weekday()],
                "icon":icon(code,1),
                "temp":"%s/%s °C"%(f1(d["temperature_2m_min"][i]),f1(d["temperature_2m_max"][i]))
            })
        code=int(c["weather_code"]); q=aq.get("european_aqi")
        new={
            "ok":True,"updated":datetime.now().strftime("%H:%M"),
            "icon":icon(code,c.get("is_day",1)),"description":desc(code),
            "temperature":f1(c["temperature_2m"]),"apparent":f1(c["apparent_temperature"]),
            "humidity":int(round(c["relative_humidity_2m"])),"pressure":f1(c["pressure_msl"]),
            "precipitation":f1(c["precipitation"]),"wind_speed":f1(c["wind_speed_10m"]),
            "wind_direction":int(round(c["wind_direction_10m"])),"wind_name":wind_name(c["wind_direction_10m"]),
            "dew_point":f1(c["dew_point_2m"]),"uv_now":f1(aq.get("uv_index",0)),
            "sunrise":d["sunrise"][0][-5:],"sunset":d["sunset"][0][-5:],
            "aqi":int(round(q)) if q is not None else "--","aqi_desc":aqi_desc(q),
            "pm25":f1(aq.get("pm2_5",0)),"pm10":f1(aq.get("pm10",0)),"forecast":forecast
        }
        with LOCK:DATA=new
        print("[%s] Dane zaktualizowane"%datetime.now().strftime("%H:%M:%S"))
    except Exception as e:
        print("Błąd pobierania danych:",e)

def updater():
    while True:
        fetch()
        time.sleep(600)

def page(d):
    days=["poniedziałek","wtorek","środa","czwartek","piątek","sobota","niedziela"]
    forecast_html=""
    for x in d.get("forecast",[]):
        forecast_html+=('<td class="forecast"><div class="fday">'+str(x["day"])+'</div>'
                        '<img class="ficon" src="'+str(x["icon"])+'">'
                        '<div class="ftemp">'+str(x["temp"])+'</div></td>')
    if not forecast_html:
        forecast_html='<td class="forecast">Pobieranie danych...</td>'

    vals={
      "__DATE__":datetime.now().strftime("%d.%m.%Y"),
      "__WEEKDAY__":days[datetime.now().weekday()],
      "__ICON__":d.get("icon","partly.png"),
      "__DESC__":d.get("description","Pobieranie danych"),
      "__TEMP__":d.get("temperature","--"),
      "__APP__":d.get("apparent","--"),
      "__AQI__":d.get("aqi","--"),
      "__AQIDESC__":d.get("aqi_desc","brak danych"),
      "__PM25__":d.get("pm25","--"),
      "__PM10__":d.get("pm10","--"),
      "__HUM__":d.get("humidity","--"),
      "__PRESS__":d.get("pressure","--"),
      "__RAIN__":d.get("precipitation","--"),
      "__UV__":d.get("uv_now","--"),
      "__WIND__":d.get("wind_speed","--"),
      "__WDIR__":d.get("wind_name","--")+" "+str(d.get("wind_direction","--"))+"°",
      "__DEW__":d.get("dew_point","--"),
      "__SUN__":d.get("sunrise","--:--")+" / "+d.get("sunset","--:--"),
      "__UPDATED__":d.get("updated","--:--"),
      "__FORECAST__":forecast_html
    }

    html='''<!DOCTYPE html><html><head><meta charset="UTF-8">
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
</style><script>
function two(n){return n<10?"0"+n:n}
function tick(){var t=new Date();document.getElementById("clock").innerHTML=two(t.getHours())+":"+two(t.getMinutes())+":"+two(t.getSeconds())}
window.onload=function(){
tick();
setInterval(tick,1000);
setTimeout(function(){
window.location.replace("/index.html?t="+new Date().getTime());
},60000);
}
</script></head><body>
<div class="header"><div id="clock" class="clock">00:00:00</div><div class="hr"><div class="date">__DATE__</div><div class="weekday">__WEEKDAY__</div><div class="city">Poznań</div></div></div>
<table class="main"><tr>
<td class="panel"><img class="bigicon" src="__ICON__"><div class="desc">__DESC__</div></td>
<td class="panel"><div class="label">TEMPERATURA</div><div class="big">__TEMP__ °C</div><div class="sub">Odczuwalna: __APP__ °C</div></td>
<td class="panel"><div class="label">JAKOŚĆ POWIETRZA</div><div class="air">AQI __AQI__ — __AQIDESC__</div><div class="air">PM2.5: __PM25__</div><div class="air">PM10: __PM10__</div></td>
</tr></table>
<table class="middle">
<tr><td class="tile"><div class="label">Wilgotność</div><div class="val">__HUM__ %</div></td>
<td class="tile"><div class="label">Ciśnienie</div><div class="val">__PRESS__ hPa</div></td>
<td class="tile"><div class="label">Opady</div><div class="val">__RAIN__ mm</div></td>
<td class="tile"><div class="label">UV teraz</div><div class="val">__UV__</div></td></tr>
<tr><td class="tile"><div class="label">Wiatr i kierunek</div><div class="val">__WIND__ km/h</div><div class="val">__WDIR__</div></td>
<td class="tile"><div class="label">Punkt rosy</div><div class="val">__DEW__ °C</div></td>
<td class="tile"><div class="label">Wschód / zachód</div><div class="val">__SUN__</div></td>
<td class="tile"><div class="label">Aktualizacja</div><div class="val">__UPDATED__</div></td></tr>
</table>
<div class="ftitle">PROGNOZA NA 3 KOLEJNE DNI</div>
<table class="ftable"><tr>__FORECAST__</tr></table>
<div class="status">Odświeżanie strony co 60 sekund • dane co 10 minut</div>
</body></html>'''
    for k,v in vals.items():
        html=html.replace(k,str(v))
    return html



@app.route("/")
@app.route("/index.html")
def index():
    with LOCK:
        d = dict(DATA)
    return Response(page(d), content_type="text/html; charset=utf-8", headers={
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "Pragma": "no-cache",
        "Expires": "0",
    })

@app.route("/<path:filename>")
def static_files(filename):
    # Obsługuje ikony używane przez istniejący HTML.
    return send_from_directory(STATIC_DIR, filename)

_started = False
_started_lock = threading.Lock()

def start_updater_once():
    global _started
    with _started_lock:
        if not _started:
            _started = True
            threading.Thread(target=updater, daemon=True).start()

start_updater_once()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    app.run(host="0.0.0.0", port=port, threaded=True)

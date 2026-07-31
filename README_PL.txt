STACJA POGODOWA — WERSJA CHMUROWA

WAŻNE:
1. Ten folder jest osobną kopią. Nie zastępuje i nie zmienia działającej wersji na laptopie.
2. Po uruchomieniu w chmurze otrzymasz nowy adres HTTPS.
3. Na bardzo starym Androidzie 4.1.2 trzeba sprawdzić, czy Samsung Internet otworzy współczesny adres HTTPS.

PLIKI:
- app.py — serwer chmurowy
- static — ikony pogodowe
- requirements.txt — wymagane pakiety
- render.yaml — ustawienia platformy Render
- Procfile — zapasowa komenda startowa

Render uruchamia aplikację komendą:
gunicorn --workers 1 --threads 4 --timeout 60 app:app

Po wdrożeniu strona odświeża się co 60 sekund, a dane pogodowe są pobierane co 10 minut.

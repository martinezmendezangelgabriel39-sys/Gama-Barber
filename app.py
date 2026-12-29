import os, secrets
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from functools import wraps
from flask import Flask, request, redirect, session, render_template_string, abort
from supabase import create_client, Client

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("HTTPS") == "1",
)
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]
supabase: Client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
TZ = ZoneInfo("America/Mexico_City")

def now():
    return datetime.now(TZ).replace(tzinfo=None)

def slots():
    t = datetime(2000, 1, 1, 9)
    end = datetime(2000, 1, 1, 21)
    result = []
    while t + timedelta(minutes=50) <= end:
        result.append(t.strftime("%H:%M:%S"))
        t += timedelta(minutes=50)
    return result

def display_time(value):
    return value[:5] if value else ""

def is_admin():
    return session.get("admin") is True

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_admin():
            return redirect("/admin")
        return fn(*args, **kwargs)
    return wrapper

BASE = """
<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gama Barber</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#111;color:#eee;font:16px system-ui}
main{max-width:680px;margin:auto;padding:20px}h1,h2,a{color:#dfb84e}
h1{text-align:center;letter-spacing:3px}section{background:#202020;border:1px solid #51472e;border-radius:14px;padding:17px;margin:14px 0}
input,select,button{font:inherit;padding:11px;border-radius:8px;border:1px solid #666;background:#292929;color:white;width:100%;margin:6px 0}
button{background:#dfb84e;color:#17130b;font-weight:bold;border:0;cursor:pointer}
small{color:#bbb}.slot{display:inline-block;padding:8px;margin:3px;border-radius:6px;background:#254536;color:#b8f3cd}
.off{background:#4d2727;color:#ffc2c2}.err{color:#ffaaa0}
a{display:inline-block;margin:8px 0}.service{padding:8px 0}
</style><main><h1>✂ GAMA BARBER</h1>
{% if msg %}<section>{{msg}}</section>{% endif %}
"""

HOME = BASE + """
{% block body %}
<section><h2>Servicios</h2>
<div class="service">✂ Corte escolar — <b>$60</b></div>
<div class="service">✂ Desvanecido — <b>$80</b></div>
</section>
<section><h2>Solicitar cita</h2><small>Todos los días · 9:00 a 21:00 · Citas de 50 minutos</small>
<form method="get"><label>Fecha<input type="date" name="day" min="{{today}}" value="{{day}}" required></label><button>Ver horarios</button></form>
{% if day %}
{% for item in times %}
<span class="slot {{'off' if not item.free else ''}}">{{item.time}} {{'Disponible' if item.free else 'No disponible'}}</span>
{% endfor %}
<form method="post" action="/reservar">
<input type="hidden" name="day" value="{{day}}">
<label>Nombre<input name="name" maxlength="80" required></label>
<label>Hora<select name="slot" required><option value="">Elige un horario</option>
{% for item in times if item.free %}<option value="{{item.time}}">{{item.time}}</option>{% endfor %}
</select></label><button>Solicitar cita</button></form>
{% endif %}</section>
<section><h2>Consultar mi cita</h2><form action="/estado"><input name="folio" placeholder="Escribe tu folio" required><button>Consultar</button></form></section>
<a href="/admin">Administración</a>
{% endblock %}
</main></body></html>
"""

def availability(day):
    all_slots = slots()
    bookings = supabase.table("citas").select("hora,estado").eq("fecha", day).in_("estado", ["pendiente", "confirmada"]).execute().data or []
    day_blocks = supabase.table("fechas_bloqueadas").select("fecha").eq("fecha", day).execute().data or []
    hour_blocks = supabase.table("horarios_bloqueados").select("hora").eq("fecha", day).execute().data or []
    busy = {display_time(b["hora"]) for b in bookings}
    blocked = {display_time(b["hora"]) for b in hour_blocks}
    is_day_blocked = bool(day_blocks)
    result = []
    for s in all_slots:
        dt = datetime.strptime(day + " " + s, "%Y-%m-%d %H:%M:%S")
        free = dt > now() and not is_day_blocked and s[:5] not in busy and s[:5] not in blocked
        result.append({"time": s[:5], "free": free})
    return result

@app.get("/")
def home():
    day = request.args.get("day", "")
    times = []
    if day:
        try:
            datetime.strptime(day, "%Y-%m-%d")
            times = availability(day)
        except ValueError:
            abort(400)
    return render_template_string(HOME, day=day, today=now().date().isoformat(), times=times)

@app.post("/reservar")
def book():
    name = request.form.get("name", "").strip()[:80]
    day = request.form.get("day", "")
    slot = request.form.get("slot", "")
    if not name or slot not in slots():
        abort(400)
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        abort(400)
    if not any(x["time"] == slot[:5] and x["free"] for x in availability(day)):
        return render_template_string(BASE + """{% block body %}<section>Ese horario ya no está disponible. <a href="/">Regresar</a></section>{% endblock %}""")
    folio = secrets.token_hex(5).upper()
    try:
        supabase.table("citas").insert({
            "nombre": name, "fecha": day, "hora": slot,
            "estado": "pendiente", "folio": folio
        }).execute()
    except Exception:
        return render_template_string(BASE + """{% block body %}<section>No se pudo guardar la solicitud. Intenta de nuevo más tarde.</section><a href="/">Inicio</a>{% endblock %}""")
    return render_template_string(BASE + """{% block body %}<section>Solicitud enviada. Está pendiente de confirmación.<h2>Folio: {{folio}}</h2>Guárdalo para consultar tu cita.<br><a href="/">Inicio</a></section>{% endblock %}""", folio=folio)

@app.get("/estado")
def status():
    folio = request.args.get("folio", "").strip().upper()
    rows = supabase.table("citas").select("fecha,hora,estado").eq("folio", folio).limit(1).execute().data or []
    row = rows[0] if rows else None
    labels = {"pendiente": "Pendiente", "confirmada": "Confirmada", "rechazada": "Rechazada"}
    return render_template_string(BASE + """{% block body %}<section>{% if row %}{{row.fecha}} {{hora}} — {{labels.get(row.estado,row.estado)}}{% else %}No encontramos ese folio.{% endif %}<br><a href="/">Inicio</a></section>{% endblock %}""",
                                  row=row, hora=display_time(row["hora"]) if row else "", labels=labels)

LOGIN = BASE + """
{% block body %}<section><h2>Acceso administrador</h2>
<form method="post"><input type="password" name="password" placeholder="Contraseña de administrador" required><button>Entrar</button></form>
</section><a href="/">Inicio</a>{% endblock %}
</main></body></html>
"""

ADMIN = BASE + """
{% block body %}
<section><h2>Bloquear fechas u horarios</h2>
<form method="post"><label>Fecha<input type="date" name="day" min="{{today}}" required></label>
<label>Horario<select name="slot"><option value="">Todo el día</option>{% for s in slots %}<option value="{{s}}">{{s}}</option>{% endfor %}</select></label>
<button name="action" value="block">Bloquear</button><button name="action" value="unblock">Desbloquear</button></form>
</section>
<section><h2>Solicitudes y citas</h2>
{% for b in bookings %}<p><b>{{b.nombre}}</b> · {{b.fecha}} {{b.hora[:5]}} · {{b.estado}}</p>
<form method="post"><input type="hidden" name="id" value="{{b.id}}">
<button name="action" value="confirmar">Confirmar</button>
<button name="action" value="rechazar">Rechazar / cancelar</button></form><hr>{% else %}<p>No hay citas todavía.</p>{% endfor %}
</section>
<section><h2>Bloqueos registrados</h2>
{% for b in blocks %}<p>{{b.fecha}} {% if b.hora %}{{b.hora[:5]}}{% else %}Todo el día{% endif %}</p>{% else %}<p>No hay bloqueos.</p>{% endfor %}
</section><form method="post"><button name="action" value="logout">Cerrar sesión</button></form><a href="/">Inicio</a>
{% endblock %}
</main></body></html>
"""

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        if not is_admin():
            password = request.form.get("password", "")
            if secrets.compare_digest(password, ADMIN_PASSWORD):
                session["admin"] = True
                return redirect("/admin")
            return render_template_string(LOGIN, msg="Contraseña incorrecta")
        action = request.form.get("action", "")
        if action == "logout":
            session.clear()
            return redirect("/")
        if action in ("block", "unblock"):
            day = request.form.get("day", "")
            slot = request.form.get("slot", "")
            try:
                datetime.strptime(day, "%Y-%m-%d")
            except ValueError:
                abort(400)
            if slot and slot not in slots():
                abort(400)
            if not slot:
                if action == "block":
                    supabase.table("fechas_bloqueadas").upsert({"fecha": day}, on_conflict="fecha").execute()
                else:
                    supabase.table("fechas_bloqueadas").delete().eq("fecha", day).execute()
            else:
                if action == "block":
                    supabase.table("horarios_bloqueados").upsert({"fecha": day, "hora": slot}, on_conflict="fecha,hora").execute()
                else:
                    supabase.table("horarios_bloqueados").delete().eq("fecha", day).eq("hora", slot).execute()
        elif action in ("confirmar", "rechazar"):
            row_id = request.form.get("id", "")
            new_status = "confirmada" if action == "confirmar" else "rechazada"
            supabase.table("citas").update({"estado": new_status}).eq("id", row_id).execute()
        return redirect("/admin")
    if not is_admin():
        return render_template_string(LOGIN)
    bookings = supabase.table("citas").select("*").order("fecha").order("hora").execute().data or []
    blocks = supabase.table("fechas_bloqueadas").select("*").order("fecha").execute().data or []
    blocks += supabase.table("horarios_bloqueados").select("*").order("fecha").order("hora").execute().data or []
    return render_template_string(ADMIN, bookings=bookings, blocks=blocks, slots=[s[:5] for s in slots()], today=now().date().isoformat())

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))

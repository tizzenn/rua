"""Pruebas de la agenda generalista: perfil, ámbito, dedupe, estados, avisos y recolector.
Ejecutar: python -m unittest discover -s tests"""
import contextlib, io, json, os, shutil, sys, tempfile, threading, unittest, urllib.error, urllib.request
import unittest.mock as mock
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TMP = Path(tempfile.mkdtemp())
CONF = TMP / "conf"
FIX = ROOT / "tests" / "fixtures"          # copia congelada de la config de EJEMPLO: las pruebas no dependen de tu perfil ni de tus fuentes
shutil.copytree(FIX, CONF)
os.environ.update(RUA_DB=str(TMP / "t.sqlite3"), RUA_CONFIG_DIR=str(CONF), RUA_ADMIN_TOKEN="t" * 32, RUA_FETCH_DELAY="0")
import core, collector, push, server  # noqa: E402

GL = ["", "xaneiro", "febreiro", "marzo", "abril", "maio", "xuño", "xullo", "agosto", "setembro", "outubro", "novembro", "decembro"]
def day(n): return (date.today() + timedelta(days=n)).isoformat()
D1, D2 = day(40), day(41)
SRC = {"name": "T", "type": "ics", "model": "activity", "status": "announced", "default_category": "cultura"}
def item(title, place="", city="", d=D1, text="", **kw): return {"title": title, "text": text, "place": place, "city": city, "date": d, "url": "", **kw}
def cats(it, src=SRC):
    ev, why = collector.to_activity(it, src); return (ev["category_ids"] if ev else None), why


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls): core.init_db()
    def setUp(self): collector._VENUES = None


class TestProfile(Base):
    def test_sample_profile_is_rap_and_configurable(self):
        p = core.get_profile()
        self.assertEqual((p["highlight"], p["notify"]), (["rap"], ["rap"]))
        self.assertIn("rap", p["interests"])

    def test_no_profile_means_neutral_agenda(self):
        empty = TMP / "empty"; empty.mkdir(exist_ok=True)
        for name in ("instance.json", "categories.json", "artists.json"):      # todo menos profile.json
            shutil.copyfile(FIX / name, empty / name)
        with mock.patch.object(core, "ROOT", empty), mock.patch.object(core, "CONFIG_DIR", empty):
            p = core.get_profile()
            self.assertEqual((p["highlight"], p["notify"], p["interests"], p["show_others"]), ([], [], {}, True))
            ev, _ = collector.to_activity(item("Hard GZ en concierto", "Vigo", "Vigo"), {**SRC, "category_ids": ["musica"]})
        self.assertNotIn("rap", ev["category_ids"])            # sin perfil, nada es «rap»

    def test_general_profile_for_another_interest(self):
        (CONF / "profile.json").write_text(json.dumps({"highlight": ["running-trail"], "notify": [], "interests": {
            "running-trail": {"keywords": ["trail", "carreira"]}}, "category_rules": {}}))
        try:
            self.assertIn("running-trail", cats(item("Trail do Miño", "Ourense", "Ourense"))[0])
            self.assertNotIn("rap", cats(item("Noite de rap", "Ourense", "Ourense"))[0])
        finally:
            shutil.copyfile(FIX / "profile.json", CONF / "profile.json")

    def test_invalid_profile_rejected(self):
        (CONF / "profile.json").write_text(json.dumps({"highlight": "rap"}))
        try:
            with self.assertRaises(ValueError): core.get_profile()
        finally:
            shutil.copyfile(FIX / "profile.json", CONF / "profile.json")


class TestCategories(Base):
    def test_artist_catalog_tags_rap_without_keyword(self):
        ev, _ = collector.to_activity(item("Hard GZ en concierto: LACOSTA II", "Sala Rouge", "Vigo"), {**SRC, "category_ids": ["musica"]})
        self.assertEqual(ev["category_ids"], ["musica", "rap"])
        self.assertIn("Hard GZ", [e["name"] for e in ev["entities"]])

    def test_rules_and_default(self):
        self.assertEqual(cats(item("Taller de cerámica", "Biblioteca - Ourense", "Ourense"))[0], ["talleres"])
        self.assertEqual(cats(item("Cousa sen clasificar", "Ourense", "Ourense"))[0], ["cultura"])

    def test_rap_in_title_always_counts_but_in_text_needs_music(self):
        self.assertIn("rap", cats(item("Obradoiro de rap", "Ourense", "Ourense"))[0])
        museum = item("Visita ao museo", "Museo - Vigo", "Vigo", text="Un percorrido polo underground e o rap dos 90")
        self.assertNotIn("rap", cats(museum)[0])
        concert = item("Concerto de sábado", "Sala X", "Vigo", text="Noite de rap e hip hop")
        self.assertIn("rap", cats(concert)[0])

    def test_unknown_source_category_is_filtered(self):
        ev, _ = collector.to_activity(item("Algo", "Vigo", "Vigo"), {**SRC, "category_ids": ["no-existe"]})
        self.assertEqual(ev["category_ids"], ["cultura"])


class TestMunicipality(Base):
    ICS = ("BEGIN:VCALENDAR\n" + "".join(
        f"BEGIN:VEVENT\nSUMMARY:{t}\nDTSTART;VALUE=DATE:{D1.replace('-', '')}\nLOCATION:{loc}\nEND:VEVENT\n" for t, loc in (
            ("A", "Museo Etnolóxico de Ribadavia - Ribadavia"), ("B", "Museo X - Ribadavia - Ourense"),
            ("C", "Biblioteca Pública de Ourense - Ourense"), ("D", "Monte Gaiás, s/n - Santiago de Compostela"),
            ("E", "Casa da Cultura - Trasmiras - Ourense"), ("F", "Sala sen municipio"))) + "END:VCALENDAR\n").encode()

    def test_ics_suffix_is_the_municipality(self):
        got = {i["title"]: collector.to_activity(i, SRC) for i in collector.read_ics(self.ICS)}
        self.assertEqual(got["A"][1], "municipio fuera de ámbito (Ribadavia)")
        self.assertEqual(got["B"][1], "municipio fuera de ámbito (Ribadavia)")     # con provincia detrás
        self.assertEqual(got["E"][1], "municipio fuera de ámbito (Trasmiras)")     # provincia de Ourense != ciudad
        self.assertEqual(got["C"][0]["municipality"], "Ourense")
        self.assertEqual(got["D"][0]["municipality"], "Santiago de Compostela")
        self.assertEqual(got["F"][1], "localidad fuera del ámbito o no verificable")

    def test_alias_and_province_text(self):
        self.assertEqual(collector.to_activity(item("X", "Auditorio", "Orense"), SRC)[0]["municipality"], "Ourense")
        self.assertEqual(collector.to_activity(item("X", "Sala", "Vigo (Pontevedra)"), SRC)[0]["municipality"], "Vigo")

    def test_sala_queen_is_mos_not_vigo(self):
        ev, why = collector.to_activity(item("Hard GZ", "Sala Queen", "Vigo"), {**SRC, "category_ids": ["musica"]})
        self.assertIsNone(ev); self.assertIn("Mos", why)
        self.assertEqual(collector.to_activity(item("X", "Sala Capitol", "Pontevedra"), SRC)[0]["municipality"], "Santiago de Compostela")

    def test_unrestricted_mode_accepts_any_municipality(self):
        cfg = core.get_instance_config()
        with mock.patch.object(core, "get_instance_config", lambda: {**cfg, "geographic_mode": "unrestricted"}):
            self.assertEqual(collector.to_activity(item("X", "Sala", "Lugo"), SRC)[0]["municipality"], "Lugo")


class TestDedupeAndStatus(Base):
    def act(self, title, source, d=D1, **kw):
        base = {"title": title, "municipality": "Vigo", "starts_at": d, "category_ids": ["musica"], "source_name": source}
        return core.upsert_activity({**base, **kw})

    def test_same_event_two_sources_different_titles(self):
        a, c1 = self.act("Hard GZ", "ICS")
        b, c2 = self.act("Hard GZ en concierto: LACOSTA II", "RSS")
        self.assertEqual((a, c1, c2), (b, True, False))
        with core.connect() as db:
            self.assertEqual({r[0] for r in db.execute("SELECT source_name FROM activity_sources WHERE activity_id=?", (a,))}, {"ICS", "RSS"})
            self.assertEqual(db.execute("SELECT title FROM activities WHERE id=?", (a,)).fetchone()[0], "Hard GZ")

    def test_different_events_are_not_merged(self):
        a, _ = self.act("Noite de jazz", "S", d=D2)
        b, c = self.act("Noite de rock", "S", d=D2)
        self.assertTrue(c and a != b)
        t1, _ = self.act("Teatro", "S", d=day(50)); t2, c2 = self.act("Teatro infantil: A bruxa", "S", d=day(50))
        self.assertTrue(c2 and t1 != t2)                       # una sola palabra común no basta

    def test_status_detection_and_no_downgrade(self):
        self.assertEqual(collector.to_activity(item("Rap en Vigo", "Vigo", "Vigo", text="Concierto CANCELADO"), SRC)[0]["status"], "cancelled")
        self.assertEqual(collector.to_activity(item("X", "Vigo", "Vigo", text="Aprazado ata nova data"), SRC)[0]["status"], "postponed")
        self.assertEqual(collector.to_activity(item("X", "Vigo", "Vigo", event_status="cancelled"), SRC)[0]["status"], "cancelled")
        i, _ = self.act("Estado Test", "S", d=day(60), status="cancelled")
        self.act("Estado Test", "S2", d=day(60), status="scheduled")
        with core.connect() as db:
            self.assertEqual(db.execute("SELECT status FROM activities WHERE id=?", (i,)).fetchone()[0], "cancelled")

    def test_jsonld_keeps_cancelled_with_status_and_presale(self):
        page = f"""<script type="application/ld+json">{{"@type":"MusicEvent","name":"Rap Show","startDate":"{D1}",
          "eventStatus":"https://schema.org/EventCancelled","location":{{"name":"Sala Rouge","address":{{"addressLocality":"Vigo"}}}},
          "performer":[{{"name":"MC Zeta"}}],"offers":{{"url":"https://t.example/x","validFrom":"2026-10-05T10:00:00+02:00"}}}}</script>""".encode()
        it = list(collector.read_jsonld(page))[0]
        ev, _ = collector.to_activity(it, {"name": "W", "type": "jsonld", "model": "activity", "category_ids": ["musica"]})
        self.assertEqual((ev["status"], ev["registration_opens_at"], ev["municipality"]), ("cancelled", "2026-10-05", "Vigo"))
        self.assertIn("MC Zeta", [e["name"] for e in ev["entities"]])


class TestReaders(Base):
    def test_rss_dates_in_galician_and_spanish(self):
        d = date.fromisoformat(D1)
        rss = f"""<rss><channel><item><title>Concerto en Vigo</title><link>https://x.example/1</link>
          <description>Data: {d.day} de {GL[d.month]} de {d.year}. Lugar: Auditorio - Vigo</description></item>
          <item><title>Charla</title><description>El {d.day} de {['','enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'][d.month]} de {d.year}</description></item>
          </channel></rss>""".encode()
        items = list(collector.read_rss(rss))
        self.assertEqual([i["date"] for i in items], [D1, D1])
        self.assertIsNone(collector.parse_date("sin fecha"))

    def test_polite_fetch_respects_robots(self):
        collector._ROBOTS.clear()
        def fake(url):
            if url.endswith("/robots.txt"): return b"User-agent: *\nDisallow: /privado\n"
            return b"ok"
        with mock.patch.object(collector, "fetch", fake):
            self.assertEqual(collector.polite_fetch("https://r.example/publico"), b"ok")
            with self.assertRaises(PermissionError): collector.polite_fetch("https://r.example/privado/x")
        collector._ROBOTS.clear()
        def f403(url):
            if url.endswith("/robots.txt"): raise urllib.error.HTTPError(url, 403, "no", {}, None)
            return b"ok"
        with mock.patch.object(collector, "fetch", f403):
            with self.assertRaises(PermissionError): collector.polite_fetch("https://r3.example/a")
        collector._ROBOTS.clear()


class Feed(BaseHTTPRequestHandler):
    BODY = b""
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/calendar"); self.end_headers(); self.wfile.write(self.BODY)
    def log_message(self, *a): pass


class TestRunAndNotify(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        mk = lambda t, loc, extra="": f"BEGIN:VEVENT\nSUMMARY:{t}\nDTSTART;VALUE=DATE:{day(33).replace('-', '')}\nLOCATION:{loc}\n{extra}END:VEVENT\n"
        Feed.BODY = ("BEGIN:VCALENDAR\n" + mk("Concerto de Rap Galego", "Sala Capitol - Santiago de Compostela")
                     + mk("Obradoiro de cerámica", "Biblioteca - Ourense") + mk("Charla en Ribadavia", "Museo - Ribadavia")
                     + "END:VCALENDAR\n").encode()
        cls.feed = HTTPServer(("127.0.0.1", 0), Feed); threading.Thread(target=cls.feed.serve_forever, daemon=True).start()
        cls.api = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler); threading.Thread(target=cls.api.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.feed.shutdown(); cls.feed.server_close(); cls.api.shutdown(); cls.api.server_close()

    def test_1_run_end_to_end_with_profile(self):
        (CONF / "sources.json").write_text(json.dumps([{"name": "ICS local", "type": "ics", "model": "activity", "status": "announced",
            "url": f"http://127.0.0.1:{self.feed.server_port}/c.ics", "default_category": "cultura", "enabled": True}]))
        try:
            with contextlib.redirect_stdout(io.StringIO()): collector.run()
        finally:
            shutil.copyfile(FIX / "sources.json", CONF / "sources.json")
        by_title = {a["title"]: a for a in core.get_activities()}
        self.assertEqual(set(by_title) & {"Concerto de Rap Galego", "Obradoiro de cerámica", "Charla en Ribadavia"},
                         {"Concerto de Rap Galego", "Obradoiro de cerámica"})        # Ribadavia fuera
        self.assertTrue(by_title["Concerto de Rap Galego"]["highlight"]); self.assertIn("rap", by_title["Concerto de Rap Galego"]["category_ids"])
        self.assertFalse(by_title["Obradoiro de cerámica"]["highlight"])
        self.assertEqual(core.get_source_status()[0]["status"] if core.get_source_status() else "ok", core.get_source_status()[0]["status"])

    def test_2_notify_only_profile_categories_once_and_alert_on_cancel(self):
        sent = []
        with mock.patch.object(push, "_send", lambda p: sent.append(p) or (1, 0)), mock.patch.object(push, "available", lambda: True), \
             contextlib.redirect_stdout(io.StringIO()):
            with core.connect() as db: db.execute("UPDATE activities SET notified_at='x', notified_status=status")   # aísla el estado: más de 3 pendientes se resumen en un solo aviso
            core.upsert_activity({"title": "Aviso Rap", "municipality": "Vigo", "starts_at": day(70), "category_ids": ["musica", "rap"]})
            core.upsert_activity({"title": "Aviso Taller", "municipality": "Vigo", "starts_at": day(70), "category_ids": ["talleres"]})
            push.notify_activities()
            titles = [p["title"] for p in sent]
            self.assertTrue(any("Aviso Rap" in t for t in titles)); self.assertFalse(any("Aviso Taller" in t for t in titles))
            sent.clear(); push.notify_activities(); self.assertEqual(sent, [])                    # no repite
            core.upsert_activity({"title": "Aviso Rap", "municipality": "Vigo", "starts_at": day(70), "category_ids": ["rap"], "status": "cancelled"})
            push.notify_activities(); self.assertEqual([p["title"] for p in sent], ["CANCELADO: Aviso Rap"])
            sent.clear(); push.notify_activities(); self.assertEqual(sent, [])

    def test_3_empty_notify_sends_nothing_and_born_cancelled_not_announced(self):
        sent = []
        with mock.patch.object(push, "_send", lambda p: sent.append(p) or (1, 0)), mock.patch.object(push, "available", lambda: True), \
             contextlib.redirect_stdout(io.StringIO()):
            core.upsert_activity({"title": "Nace Cancelado", "municipality": "Vigo", "starts_at": day(71), "category_ids": ["rap"], "status": "cancelled"})
            push.notify_activities(); self.assertFalse(any("Nace Cancelado" in p["title"] for p in sent))
            (CONF / "profile.json").write_text(json.dumps({"notify": []}))
            try:
                core.upsert_activity({"title": "Sin Avisos", "municipality": "Vigo", "starts_at": day(72), "category_ids": ["rap"]})
                sent.clear(); push.notify_activities(); self.assertEqual(sent, [])
            finally:
                shutil.copyfile(FIX / "profile.json", CONF / "profile.json")

    def test_4_mark_only_marks_without_sending(self):
        core.upsert_activity({"title": "Solo Marcar", "municipality": "Ourense", "starts_at": day(73), "category_ids": ["rap"]})
        with mock.patch.object(push, "_send", side_effect=AssertionError("no debe enviar")), contextlib.redirect_stdout(io.StringIO()):
            push.notify_activities(mark_only=True)
        with core.connect() as db:
            self.assertIsNotNone(db.execute("SELECT notified_at FROM activities WHERE title='Solo Marcar'").fetchone()[0])

    def test_5_api_profile_and_activities_highlight(self):
        base = f"http://127.0.0.1:{self.api.server_port}"
        prof = json.loads(urllib.request.urlopen(base + "/api/profile").read())
        self.assertEqual((prof["highlight"], prof["notify"], prof["show_others"]), (["rap"], ["rap"], True))
        acts = json.loads(urllib.request.urlopen(base + "/api/activities").read())["activities"]
        self.assertTrue(all("highlight" in a and "notified_at" not in a for a in acts))

    def test_6_inspect_runs_and_explains(self):
        (CONF / "sources.json").write_text(json.dumps([{"name": "ICS local", "type": "ics", "model": "activity", "status": "announced",
            "url": f"http://127.0.0.1:{self.feed.server_port}/c.ics", "default_category": "cultura"}]))
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out): collector.inspect("ICS local")
        finally:
            shutil.copyfile(FIX / "sources.json", CONF / "sources.json")
        t = out.getvalue()
        self.assertIn("Elementos leídos: 3", t); self.assertIn("★", t); self.assertIn("municipio fuera de ámbito (Ribadavia)", t)


class TestLaGanzua(Base):
    def test_jsonld_genre_tags_reach_the_interest_matcher(self):
        page = f"""<script type="application/ld+json">{{"@type":"MusicEvent","name":"Noite grande","startDate":"{D1}",
          "genre":["Urbana","HipHop Rap","Trap"],"location":{{"name":"Sala Capitol","address":{{"addressLocality":"Santiago de Compostela"}}}}}}</script>""".encode()
        it = list(collector.read_jsonld(page))[0]
        self.assertIn("HipHop Rap", it["text"])
        ev, _ = collector.to_activity(it, {"name": "G", "type": "jsonld", "model": "activity", "category_ids": ["musica"]})
        self.assertIn("rap", ev["category_ids"]); self.assertEqual(ev["municipality"], "Santiago de Compostela")
        pop = page.replace(b'"HipHop Rap","Trap"', b'"Pop Rock"')
        ev2, _ = collector.to_activity(list(collector.read_jsonld(pop))[0], {"name": "G", "type": "jsonld", "model": "activity", "category_ids": ["musica"]})
        self.assertNotIn("rap", ev2["category_ids"])

    def test_legacy_classify_accepts_province_suffix_but_not_other_cities(self):
        ok = lambda place: collector.classify("Rap night", place, None, "Rap night")[0]
        self.assertEqual(ok("Sala Capitol Santiago De Compostela, A Coruña"), "Santiago de Compostela")
        self.assertEqual(ok("Sala Rouge Vigo, Pontevedra"), "Vigo")
        self.assertIsNone(ok("Palacio De La Ópera A Coruña"))
        self.assertIsNone(ok("Sala Queen Mos"))

    def test_known_venues_from_listings(self):
        for place, expected in (("Sala Sónar", "Santiago de Compostela"), ("Teatro Afundación", "Vigo"), ("Café Cultural Auriense", "Ourense")):
            ev, why = collector.to_activity(item("Concerto", place, ""), SRC)
            self.assertEqual(ev["municipality"] if ev else why, expected)
        self.assertIn("A Coruña", collector.to_activity(item("Concerto", "Sala Pantalán", ""), SRC)[1])


class TestHealthAndReview(Base):
    def write_sources(self, names, disabled=()):
        (CONF / "sources.json").write_text(json.dumps([{"name": n, "type": "ics", "url": "https://x.example/" + n, "enabled": n not in disabled} for n in names]))

    def tearDown(self): shutil.copyfile(FIX / "sources.json", CONF / "sources.json")

    def test_health_alert_once_recovery_and_zero_items_count_as_bad(self):
        self.write_sources(["Salud A", "Salud B", "Salud C"], disabled=("Salud C",))
        sent = []
        with mock.patch.object(push, "_send", lambda p: sent.append(p) or (1, 0)), mock.patch.object(push, "available", lambda: True), \
             contextlib.redirect_stdout(io.StringIO()):
            core.record_source_run("Salud A", "ics", "error", error="HTTP 500")
            core.record_source_run("Salud A", "ics", "ok", fetched=0)                  # 0 elementos = mala
            self.assertEqual(push.notify_health(), 0)                                   # solo 2 seguidas
            core.record_source_run("Salud A", "ics", "ok", fetched=0)
            for _ in range(3): core.record_source_run("Salud C", "ics", "error", error="x")      # desactivada: se ignora
            self.assertEqual(push.notify_health(), 1)
            self.assertEqual(sent[0]["title"], "Rúa: fuente sin datos"); self.assertIn("Salud A", sent[0]["body"])
            sent.clear(); core.record_source_run("Salud A", "ics", "error", error="x")
            self.assertEqual(push.notify_health(), 0); self.assertEqual(sent, [])       # no repite
            core.record_source_run("Salud A", "ics", "ok", fetched=7)                   # se recupera
            self.assertEqual(core.consecutive_bad("Salud A"), 0); push.notify_health()
            for _ in range(3): core.record_source_run("Salud A", "ics", "ok", fetched=0)
            self.assertEqual(push.notify_health(), 1)                                   # nueva avería: avisa otra vez

    def test_health_without_push_does_not_mark_as_alerted(self):
        self.write_sources(["Salud D"])
        for _ in range(3): core.record_source_run("Salud D", "ics", "error", error="caída")
        with mock.patch.object(push, "available", lambda: False), contextlib.redirect_stdout(io.StringIO()) as out:
            push.notify_health()
        self.assertIn("Salud D", out.getvalue()); self.assertEqual(len(core.pending_source_alerts()), 1)   # sigue pendiente

    def test_status_endpoint_reports_unhealthy(self):
        self.write_sources(["Salud E"])
        for _ in range(3): core.record_source_run("Salud E", "ics", "ok", fetched=0)
        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            data = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{srv.server_port}/api/status").read())
        finally:
            srv.shutdown(); srv.server_close()
        self.assertEqual(data["unhealthy"], 1)
        self.assertEqual(next(s for s in data["sources"] if s["name"] == "Salud E")["consecutive_bad"], 3)

    def test_inferred_interest_is_pending_but_source_category_is_not(self):
        ev, _ = collector.to_activity(item("Noite de rap", "Sala Rouge", "Vigo"), {**SRC, "category_ids": ["musica"]})
        self.assertEqual(ev["review"], "pending")
        plain, _ = collector.to_activity(item("Taller de cerámica", "Biblioteca - Ourense", "Ourense"), SRC)
        self.assertEqual(plain["review"], "")

    def test_reject_hides_everywhere_and_stays_rejected(self):
        a, _ = core.upsert_activity({"title": "Falso Positivo Rap", "municipality": "Vigo", "starts_at": day(80), "category_ids": ["musica", "rap"], "review": "pending"})
        self.assertIn("Falso Positivo Rap", [x["title"] for x in core.review_list("pending")])
        core.review_action(a, "reject")
        self.assertNotIn("Falso Positivo Rap", [x["title"] for x in core.get_activities()])
        sent = []
        with mock.patch.object(push, "_send", lambda p: sent.append(p) or (1, 0)), mock.patch.object(push, "available", lambda: True), \
             contextlib.redirect_stdout(io.StringIO()):
            push.notify_activities()
        self.assertFalse(any("Falso Positivo Rap" in p["title"] for p in sent))
        core.upsert_activity({"title": "Falso Positivo Rap", "municipality": "Vigo", "starts_at": day(80), "category_ids": ["rap"], "review": "pending"})
        self.assertNotIn("Falso Positivo Rap", [x["title"] for x in core.get_activities()])            # la fuente no lo resucita
        self.assertIn("Falso Positivo Rap", [x["title"] for x in core.review_list("rejected")])
        core.review_action(a, "restore"); self.assertIn("Falso Positivo Rap", [x["title"] for x in core.get_activities()])
        core.review_action(a, "confirm")
        self.assertNotIn("Falso Positivo Rap", [x["title"] for x in core.review_list("pending")])

    def test_review_validation_and_admin_api_requires_token(self):
        with self.assertRaises(ValueError): core.review_action(1, "borrar")
        with self.assertRaises(ValueError): core.review_action(999999, "confirm")
        with self.assertRaises(ValueError): core.review_list("otra")
        with self.assertRaises(ValueError): core.validate_activity({"title": "X", "municipality": "Vigo", "starts_at": D1, "category_ids": ["rap"], "review": "ok"})
        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}"
        def call(path, data=None, token=None):
            h = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
            r = urllib.request.Request(base + path, data=json.dumps(data).encode() if data is not None else None, headers=h)
            try:
                with urllib.request.urlopen(r) as x: return x.status
            except urllib.error.HTTPError as e: return e.code
        try:
            self.assertEqual(call("/api/admin/review"), 403); self.assertEqual(call("/api/admin/review", {"id": 1, "action": "reject"}), 403)
            self.assertEqual(call("/api/admin/review", token="x" * 32), 403)
            self.assertEqual(call("/api/admin/review", token="t" * 32), 200)
            self.assertEqual(call("/api/admin/review?state=otra", token="t" * 32), 400)
            self.assertEqual(call("/api/admin/review", {"action": "confirm"}, token="t" * 32), 400)
            self.assertEqual(call("/api/admin/review", {"id": 999999, "action": "confirm"}, token="t" * 32), 400)
        finally:
            srv.shutdown(); srv.server_close()


class TestRound4(Base):
    def test_jsonld_pages_dedupe_repeated_cards(self):
        card = lambda n, d: f"""<script type="application/ld+json">{{"@type":"MusicEvent","name":"{n}","startDate":"{d}","url":"https://x.example/{n}",
          "location":{{"name":"Sala Rouge","address":{{"addressLocality":"Vigo"}}}}}}</script>"""
        p1 = (card("Al-Safir", D1) + card("Reality", D2)).encode(); p2 = (card("Al-Safir", D1) + card("Otro", D2)).encode()
        pages = {"https://www.laganzua.net/p1": p1, "https://www.laganzua.net/p2": p2}
        src = {"name": "G", "type": "jsonld", "url": "https://www.laganzua.net/p1", "urls": list(pages)}
        with mock.patch.object(collector, "polite_fetch", lambda u: pages[u]):
            items = list(collector.collect_jsonld_pages(src))
        self.assertEqual(sorted(i["title"] for i in items), ["Al-Safir", "Otro", "Reality"])

    def test_gitignore_protects_database_and_keys(self):
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for pattern in ("*.sqlite3", "*.pem", "__pycache__/", ".env"):
            self.assertIn(pattern, ignored)

    def test_dry_run_discard_lines_show_the_title(self):
        (CONF / "sources.json").write_text(json.dumps([{"name": "ICS dry", "type": "ics", "model": "activity", "url": "http://127.0.0.1:1/x", "enabled": True}]))
        ics = f"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Evento en Lugo\nDTSTART;VALUE=DATE:{D1.replace('-', '')}\nLOCATION:Museo - Lugo\nEND:VEVENT\nEND:VCALENDAR\n".encode()
        out = io.StringIO()
        try:
            with mock.patch.object(collector, "fetch", lambda u: ics), contextlib.redirect_stdout(out): collector.run(dry=True)
        finally:
            shutil.copyfile(FIX / "sources.json", CONF / "sources.json")
        self.assertIn("DESCARTADO: municipio fuera de ámbito (Lugo) | Evento en Lugo", out.getvalue())


import xml.etree.ElementTree as ET
import publish_static, apply_review, ci_notify


class TestFreeHosting(Base):
    def new(self, title, d=None, cats_=("musica", "rap"), **kw):
        return core.upsert_activity({"title": title, "municipality": "Vigo", "starts_at": d or day(90), "category_ids": list(cats_), "source_url": "https://x.example/" + title.replace(" ", "-"), **kw})[0]

    def test_static_site_files_and_privacy(self):
        self.new("Sitio Rap Uno", venue_name=None) if False else self.new("Sitio Rap Uno")
        self.new("Sitio Taller Uno", cats_=("talleres",))
        out = TMP / "site1"
        info = publish_static.build(str(out))
        self.assertGreaterEqual(info["highlighted"], 1)
        for name in ("index.html", "activities.json", "profile.json", "categories.json", "status.json", "feed.xml", ".nojekyll",
                     "api/activities", "api/profile", "api/categories", "api/status"):
            self.assertTrue((out / name).exists(), name)
        data = json.loads((out / "activities.json").read_text(encoding="utf-8"))
        self.assertEqual(data["count"], len(data["activities"]))
        for a in data["activities"]:
            self.assertNotIn("fingerprint", a); self.assertNotIn("created_at", a); self.assertNotIn("notified_at", a)
        self.assertEqual((out / "api" / "activities").read_text(encoding="utf-8"), (out / "activities.json").read_text(encoding="utf-8"))
        self.assertNotIn("Sitio Rap Uno", (out / "index.html").read_text(encoding="utf-8"))      # la página carga los datos, no los incrusta
        status = json.loads((out / "status.json").read_text(encoding="utf-8"))
        self.assertTrue(all("error" not in s and "url" not in s for s in status["sources"]))     # sin errores ni URLs internas

    def test_rss_only_highlighted_escaped_and_cancelled_marked(self):
        self.new("Rss <b>Rap</b> & Co"); self.new("Rss Taller", cats_=("talleres",)); self.new("Rss Cancelado Rap", status="cancelled")
        feed = publish_static.rss(core.get_activities(limit=1000), "https://u.github.io/rua", core.get_profile())
        root = ET.fromstring(feed)                       # XML válido aunque el título tenga <b> y &
        titles = [i.findtext("title") for i in root.iter("item")]
        self.assertIn("Rss <b>Rap</b> & Co", titles); self.assertIn("[CANCELADO] Rss Cancelado Rap", titles)
        self.assertNotIn("Rss Taller", titles)
        self.assertTrue(any("rua:activity:" in (g.text or "") and g.text.endswith(":cancelled") for g in root.iter("guid")))
        self.assertIn("https://u.github.io/rua/feed.xml", feed)

    def test_review_json_rejects_confirms_and_is_idempotent(self):
        a = self.new("Rev Falso Rap", d=day(91), review="pending"); self.new("Rev Bueno Rap", d=day(91), review="pending")
        self.new("Rev Falso Rap", d=day(92), review="pending")
        f = TMP / "review.json"
        f.write_text(json.dumps({"reject": [{"title": "rev falso rap", "date": day(91)}], "confirm": [{"title": "Rev Bueno Rap"}, {"title": "No Existe"}]}))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            n1 = apply_review.apply(f); n2 = apply_review.apply(f)
        self.assertEqual((n1, n2), (2, 2))                          # idempotente: mismo resultado, sin duplicar efectos
        self.assertIn("no coincide", out.getvalue())
        titles = [(x["title"], x["starts_at"][:10]) for x in core.get_activities()]
        self.assertNotIn(("Rev Falso Rap", day(91)), titles); self.assertIn(("Rev Falso Rap", day(92)), titles)   # la otra fecha sigue
        self.assertNotIn("Rev Bueno Rap", [x["title"] for x in core.review_list("pending")])
        core.upsert_activity({"title": "Rev Falso Rap", "municipality": "Vigo", "starts_at": day(91), "category_ids": ["rap"]})
        self.assertNotIn(("Rev Falso Rap", day(91)), [(x["title"], x["starts_at"][:10]) for x in core.get_activities()])   # no resucita

    def test_review_json_malformed_is_ignored_not_fatal(self):
        f = TMP / "bad.json"
        for content in ("{ no es json", json.dumps(["lista"]), json.dumps({"reject": "texto"}), json.dumps({"reject": [{"sin": "titulo"}]})):
            f.write_text(content)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(apply_review.apply(f), 0)
            self.assertIn("AVISO", out.getvalue())

    def test_ntfy_publishes_json_once_and_marks_only_on_success(self):
        push.notify_activities(mark_only=True) if False else None
        with mock.patch.object(push, "_send", lambda p: (1, 0)), mock.patch.object(push, "available", lambda: True), contextlib.redirect_stdout(io.StringIO()):
            push.notify_activities()                                 # marca todo lo anterior como ya avisado
        self.new("Ntfy Rap Ñandú — Edición", d=day(95))
        calls = []
        class Resp:
            status = 200
            def __enter__(s): return s
            def __exit__(s, *a): return False
        def fake_urlopen(req, timeout=0): calls.append(req); return Resp()
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": "topic-largo-12345"}), mock.patch.object(ci_notify.urllib.request, "urlopen", fake_urlopen), \
             contextlib.redirect_stdout(io.StringIO()):
            ci_notify.main(); first = len(calls); ci_notify.main()
        self.assertEqual(first, 1); self.assertEqual(len(calls), 1)               # no repite
        body = json.loads(calls[0].data.decode("utf-8"))
        self.assertEqual(body["topic"], "topic-largo-12345"); self.assertIn("Ñandú — Edición", body["title"])
        self.assertTrue(body["click"].startswith("https://") or body["click"].startswith("http://"))
        # fallo de ntfy: no se marca como avisado y se reintenta en la siguiente ejecución
        self.new("Ntfy Fallo Rap", d=day(96))
        def boom(req, timeout=0): raise OSError("sin red")
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": "topic-largo-12345"}), mock.patch.object(ci_notify.urllib.request, "urlopen", boom), contextlib.redirect_stdout(io.StringIO()):
            ci_notify.main()
        calls.clear()
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": "topic-largo-12345"}), mock.patch.object(ci_notify.urllib.request, "urlopen", fake_urlopen), contextlib.redirect_stdout(io.StringIO()):
            ci_notify.main()
        self.assertEqual(len(calls), 1); self.assertIn("Ntfy Fallo Rap", json.loads(calls[0].data.decode())["message"] + json.loads(calls[0].data.decode())["title"])

    def test_ntfy_without_or_with_bad_topic_does_nothing(self):
        for env in ({}, {"NTFY_TOPIC": "corto"}, {"NTFY_TOPIC": "con espacios y símbolos!!"}):
            with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(ci_notify.urllib.request, "urlopen", side_effect=AssertionError("no debe publicar")), \
                 contextlib.redirect_stdout(io.StringIO()):
                if "NTFY_TOPIC" not in env: os.environ.pop("NTFY_TOPIC", None)
                self.assertEqual(ci_notify.main(), 0)

    def test_workflow_file_has_what_free_hosting_needs(self):
        wf = (ROOT / ".github" / "workflows" / "rua-agenda.yml").read_text(encoding="utf-8")
        for needle in ("cron:", "workflow_dispatch", "rua-state", "deploy-pages", "upload-pages-artifact", "NTFY_TOPIC",
                       "python collector.py --no-notify", "python apply_review.py", "python publish_static.py site", "pages: write"):
            self.assertIn(needle, wf)
        self.assertNotIn("secrets.GITHUB_TOKEN", wf.replace("github.token", ""))   # solo el token por defecto, sin secretos propios salvo ntfy


class TestLiveConfigIsValid(Base):
    """Valida los ficheros REALES del proyecto sin afirmar su contenido: así se puede personalizar la agenda
    (configure.py, sources.json, profile.json…) y el despliegue sigue pasando las pruebas."""

    def test_live_files_parse_and_pass_the_validators(self):
        with mock.patch.object(core, "CONFIG_DIR", ROOT):
            cfg = core.get_instance_config(); prof = core.get_profile()
        self.assertIn(cfg["geographic_mode"], ("local", "regional", "unrestricted", "reach"))
        valid = {c["id"] for c in json.loads((ROOT / "categories.json").read_text(encoding="utf-8"))}
        used = set(prof["highlight"]) | set(prof["notify"]) | set(prof["interests"]) | set(prof["category_rules"])
        self.assertTrue(used <= valid, f"profile.json usa categorías inexistentes: {sorted(used - valid)}")
        server.validate_sources(json.loads((ROOT / "sources.json").read_text(encoding="utf-8")))
        for name in ("venues.json", "artists.json", "review.json"):
            if (ROOT / name).exists(): json.loads((ROOT / name).read_text(encoding="utf-8"))

    def test_every_shipped_preset_is_valid(self):
        valid = {c["id"] for c in json.loads((ROOT / "categories.json").read_text(encoding="utf-8"))}
        for path in sorted((ROOT / "presets").glob("*.json")):
            p = json.loads(path.read_text(encoding="utf-8"))
            used = set(p.get("highlight", [])) | set(p.get("notify", [])) | set(p.get("interests", {})) | set(p.get("category_rules", {}))
            self.assertTrue(used <= valid, f"{path.name}: {sorted(used - valid)}")


class TestNoTimeBombs(unittest.TestCase):
    """Un test con una fecha fija «de futuro» se vuelve rojo el día que esa fecha pasa y, si el despliegue depende de las pruebas,
    bloquea la publicación (pasó con una ficha del 5-12-2026). Las fechas de las pruebas deben ser relativas a hoy."""

    ALLOWED = ("validFrom", "_date(", "2026-10-05", "Caso real:", "Nadal Bus Vigo 2026/2027")     # datos de entrada que no se comparan con hoy

    def test_no_absolute_future_dates_in_tests(self):
        offenders = []
        for n, line in enumerate((ROOT / "tests" / "test_rua.py").read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\b20(2[6-9]|30)-\d\d-\d\d\b", line) and not any(a in line for a in self.ALLOWED) and "TestNoTimeBombs" not in line:
                offenders.append(f"{n}: {line.strip()[:100]}")
        self.assertEqual(offenders, [], "fechas absolutas que caducarán; usa day(n):\n" + "\n".join(offenders))

    def test_scheduled_runs_are_not_gated_by_the_test_suite(self):
        wf = (ROOT / ".github" / "workflows" / "rua-agenda.yml").read_text(encoding="utf-8")
        step = wf[wf.index("- name: Pruebas"):wf.index("- name: Recolectar")]
        self.assertIn("if: github.event_name == 'push'", step)


if __name__ == "__main__":
    unittest.main()


import configure


class TestConfigureAnyPlaceAnyAudience(Base):
    def setUp(self):
        super().setUp()
        self.conf = TMP / f"cfg-{id(self)}"
        shutil.copytree(CONF, self.conf, dirs_exist_ok=True, ignore=shutil.ignore_patterns("tests", "site", "state", "*.sqlite3"))
        self.patch = mock.patch.object(core, "CONFIG_DIR", self.conf); self.patch.start()

    def tearDown(self): self.patch.stop()

    def run_cfg(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = configure.main(list(argv))
        return code, out.getvalue()

    def test_every_preset_is_valid_and_only_rap_is_marked_as_example(self):
        valid = {c["id"] for c in json.loads((FIX / "categories.json").read_text(encoding="utf-8"))}
        found = configure.presets()
        self.assertTrue({"rap", "running", "cultura", "neutral"} <= set(found))
        for name, p in found.items():
            self.run_cfg("--profile", name)
            prof = core.get_profile()
            used = set(prof["highlight"]) | set(prof["notify"]) | set(prof["interests"]) | set(prof["category_rules"])
            self.assertTrue(used <= valid, f"{name}: {used - valid}")
            self.assertEqual(prof["example"], name == "rap", name)
        self.run_cfg("--profile", "neutral")
        prof = core.get_profile()
        self.assertEqual((prof["highlight"], prof["notify"], prof["interests"]), ([], [], {}))

    def test_other_place_and_audience(self):
        code, out = self.run_cfg("--name", "Agenda de Lugo", "--municipalities", "Lugo, Ribadeo", "--provinces", "Lugo", "--aliases", "Lucus=Lugo", "--profile", "running")
        self.assertEqual(code, 0); self.assertIn("Lugo, Ribadeo", out); self.assertIn("running-trail", out)
        cfg = core.get_instance_config()
        self.assertEqual((cfg["name"], cfg["municipalities"], cfg["municipality_aliases"]), ("Agenda de Lugo", ["Lugo", "Ribadeo"], {"Lucus": "Lugo"}))
        src = {"name": "S", "type": "ics", "model": "activity", "status": "announced"}
        ev, _ = collector.to_activity(item("Carreira popular de Lugo", "Pavillón", "Lucus"), src)
        self.assertEqual(ev["municipality"], "Lugo"); self.assertIn("running-trail", ev["category_ids"])      # alias + interés nuevo
        self.assertIsNone(collector.to_activity(item("Carreira en Vigo", "Praza", "Vigo"), src)[0])        # Vigo ya no es de esta agenda
        rap, _ = collector.to_activity(item("Noite de rap", "Sala", "Lugo"), {**src, "category_ids": ["musica"]})
        self.assertNotIn("rap", rap["category_ids"])                                                         # el ejemplo de rap ya no manda

    def test_everywhere_accepts_any_municipality(self):
        self.run_cfg("--everywhere", "--profile", "neutral")
        self.assertEqual(core.get_instance_config()["geographic_mode"], "unrestricted")
        src = {"name": "S", "type": "ics", "model": "activity"}
        for place in ("Madrid", "Valparaíso"):
            ev, _ = collector.to_activity(item("Concierto en la plaza", "Plaza", place), src)
            self.assertEqual(ev["municipality"], place)

    def test_back_to_the_example_profile(self):
        self.run_cfg("--profile", "neutral"); self.run_cfg("--profile", "rap")
        prof = core.get_profile()
        self.assertTrue(prof["example"]); self.assertIn("rap", prof["interests"])

    def test_bad_arguments_fail_clearly_and_change_nothing(self):
        before = (self.conf / "instance.json").read_text(encoding="utf-8")
        for argv in (["--profile", "no-existe"], ["--everywhere", "--municipalities", "Lugo"], ["--aliases", "sinigual"],
                     ["--municipalities", " , "], ["--aliases", "=Lugo"]):
            with self.assertRaises(SystemExit): self.run_cfg(*argv)
        self.assertEqual((self.conf / "instance.json").read_text(encoding="utf-8"), before)

    def test_clear_sources_keeps_a_backup_and_is_opt_in(self):
        original = (self.conf / "sources.json").read_text(encoding="utf-8")
        _, out = self.run_cfg("--municipalities", "Lugo")
        self.assertEqual((self.conf / "sources.json").read_text(encoding="utf-8"), original)    # sin la opción, no se toca
        self.assertIn("sources.json", out)                                                       # y se avisa
        self.run_cfg("--municipalities", "Lugo", "--clear-sources", "--clear-venues")
        self.assertEqual(json.loads((self.conf / "sources.json").read_text(encoding="utf-8")), [])
        self.assertEqual((self.conf / "sources.json.bak").read_text(encoding="utf-8"), original)
        self.assertEqual(json.loads((self.conf / "venues.json").read_text(encoding="utf-8")), {"venues": []})

    def test_profile_example_flag_is_public_and_validated(self):
        with mock.patch.object(core, "CONFIG_DIR", self.conf):
            self.assertTrue(core.get_profile()["example"] in (True, False))
            (self.conf / "profile.json").write_text(json.dumps({"example": "si"}))
            with self.assertRaises(ValueError): core.get_profile()


class TestEngineeringReviewRegressions(Base):
    """Cada prueba fija un defecto encontrado en la revisión técnica y reproducido antes de corregirlo."""

    def act(self, title, d, municipality="Vigo", **kw):
        return core.upsert_activity({"title": title, "municipality": municipality, "starts_at": d, "category_ids": ["cultura"], **kw})

    # -- duplicados -------------------------------------------------------------------------------------------
    def test_distinct_events_are_not_merged_by_the_fuzzy_matcher(self):
        for a, b in (("Visita guiada ao museo", "Visita guiada ao castelo"),
                     ("Taller de cerámica para adultos", "Taller de cerámica para nenos"),
                     ("Concierto de Navidad del coro", "Concierto de Navidad de la banda"), ("Teatro", "Teatro infantil")):
            self.assertFalse(core.similar_titles(a, b), (a, b))
        for a, b in (("Hard GZ", "Hard GZ en concierto: LACOSTA II"), ("Museo en familia", "Museo en familia: obradoiro de cerámica")):
            self.assertTrue(core.similar_titles(a, b), (a, b))

    def test_same_day_sessions_far_apart_in_time_are_not_the_same_event(self):
        base = day(120)
        a, _ = self.act("Función Marea Alta Test", base + "T11:00:00+01:00")
        b, c = self.act("Función Marea Alta Test: sesión tarde", base + "T20:00:00+01:00")
        self.assertTrue(c and a != b)                                           # 9 h de diferencia: dos sesiones
        x, _ = self.act("Función Marea Baja Test", base + "T20:00:00+01:00")
        y, c2 = self.act("Función Marea Baja Test: estreno", base + "T21:00:00+01:00")
        self.assertTrue(not c2 and x == y)                                      # 1 h: es el mismo evento en dos fuentes
        z, c3 = self.act("Función Marea Baja Test: gala", base + "T00:00:00")   # sin hora: no puede descartarse por horario
        self.assertTrue(not c3 and z == x)

    # -- actividades de varios días ---------------------------------------------------------------------------
    def ics(self, start, end, title="Exposición larga"):
        e = f"DTEND;VALUE=DATE:{end.replace('-', '')}\n" if end else ""
        return f"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:{title}\nDTSTART;VALUE=DATE:{start.replace('-', '')}\n{e}LOCATION:Museo - Vigo\nEND:VEVENT\nEND:VCALENDAR\n".encode()

    def test_exhibition_that_started_in_the_past_but_is_still_open_is_kept(self):
        it = list(collector.read_ics(self.ics(day(-10), day(20))))[0]
        self.assertEqual(it["ends_at"], day(19))                                # DTEND de día completo es exclusivo
        ev, why = collector.to_activity(it, SRC)
        self.assertIsNotNone(ev, why); self.assertEqual(ev["ends_at"], day(19))
        core.upsert_activity(ev)
        self.assertIn("Exposición larga", [a["title"] for a in core.get_activities()])

    def test_finished_multi_day_event_is_past_and_single_day_has_no_end(self):
        it = list(collector.read_ics(self.ics(day(-10), day(-1))))[0]           # acabó ayer
        self.assertEqual(collector.to_activity(it, SRC)[1], "pasado")
        one = list(collector.read_ics(self.ics(day(5), day(6))))[0]             # un solo día (DTEND exclusivo = día siguiente)
        self.assertEqual(one["ends_at"], "")
        self.assertEqual(list(collector.read_ics(self.ics(day(5), None)))[0]["ends_at"], "")

    def test_ongoing_events_do_not_float_above_today_in_the_order(self):
        core.upsert_activity({"title": "Orden en curso", "municipality": "Vigo", "starts_at": day(-30), "ends_at": day(60), "category_ids": ["cultura"]})
        core.upsert_activity({"title": "Orden mañana", "municipality": "Vigo", "starts_at": day(1), "category_ids": ["cultura"]})
        titles = [a["title"] for a in core.get_activities(unlimited=True)]
        self.assertLess(titles.index("Orden en curso"), titles.index("Orden mañana"))   # en curso = «hoy», antes que mañana
        core.upsert_activity({"title": "Orden terminada", "municipality": "Vigo", "starts_at": day(-30), "ends_at": day(-2), "category_ids": ["cultura"]})
        self.assertNotIn("Orden terminada", [a["title"] for a in core.get_activities(unlimited=True)])

    # -- nombres de artista ambiguos --------------------------------------------------------------------------
    def test_common_words_in_the_artist_catalog_do_not_trigger_rap(self):
        for t, place in (("Ánima Teatro presenta «O bosque»", "Auditorio - Vigo"), ("Cuentacuentos en el Arce", "Biblioteca - Ourense"),
                         ("Kaixo! Encuentro de euskaldunes", "Casa de Cultura - Vigo"), ("Under 18: taller de robótica", "Aula - Ourense"),
                         ("Aid: jornada de voluntariado", "Centro - Ourense")):
            ev, why = collector.to_activity(item(t, place, place.split(" - ")[-1]), SRC)
            self.assertNotIn("rap", ev["category_ids"], t)

    def test_distinctive_names_and_musical_context_still_detect_rap(self):
        self.assertIn("rap", cats(item("Hard GZ en concierto", "Sala X - Vigo", "Vigo"))[0])               # nombre distintivo
        self.assertIn("rap", cats(item("Ánima en concierto", "Sala X - Vigo", "Vigo"))[0])                 # contexto musical por regla
        ev, _ = collector.to_activity(item("Ánima", "Sala X", "Vigo"), {**SRC, "category_ids": ["musica"]})   # fuente de música
        self.assertIn("rap", ev["category_ids"])

    # -- robustez del recolector -------------------------------------------------------------------------------
    def test_one_broken_item_does_not_abort_the_run_and_rejections_are_reported(self):
        good = {"title": "Concerto de rap robusto", "text": "", "place": "Sala - Vigo", "city": "Vigo", "date": day(60), "url": ""}
        bad = {"title": "Roto", "text": "", "place": "Sala - Vigo", "city": "Vigo", "date": day(60), "url": ""}
        real = collector.to_activity
        def flaky(it, s):
            if it["title"] == "Roto": raise RuntimeError("fallo simulado")
            return real(it, s)
        srcs = [{"name": "Robusta", "type": "ics", "model": "activity", "url": "https://x.example/a", "enabled": True, "default_category": "cultura"}]
        (CONF / "sources.json").write_text(json.dumps(srcs))
        try:
            out = io.StringIO()
            with mock.patch.object(collector, "collect", lambda s: iter([bad, good])), mock.patch.object(collector, "to_activity", flaky), contextlib.redirect_stdout(out):
                collector.run()
        finally:
            shutil.copyfile(FIX / "sources.json", CONF / "sources.json")
        self.assertIn("Concerto de rap robusto", [a["title"] for a in core.get_activities(unlimited=True)])
        self.assertIn("error interno (RuntimeError)", out.getvalue())
        (CONF / "sources.json").write_text(json.dumps(srcs))
        try:
            out = io.StringIO()
            with mock.patch.object(collector, "collect", lambda s: iter([{**good, "title": "Otro rap"}])), \
                 mock.patch.object(core, "upsert_activity", side_effect=ValueError("categoría inexistente")), contextlib.redirect_stdout(out):
                collector.run()
        finally:
            shutil.copyfile(FIX / "sources.json", CONF / "sources.json")
        self.assertIn("rechazada al guardar: categoría inexistente", out.getvalue())

    # -- exportación estática ---------------------------------------------------------------------------------
    def test_static_export_has_no_silent_cap_and_truncates_long_descriptions(self):
        with core.connect() as db:
            db.execute("DELETE FROM activities")
        for i in range(1100):
            core.upsert_activity({"title": f"Masiva {i:04d} zeta{i}", "description": "d" * 5000, "municipality": "Vigo",
                                  "starts_at": day(10 + i % 200), "category_ids": ["cultura"]})
        out = TMP / "site-big"
        with contextlib.redirect_stdout(io.StringIO()): publish_static.build(str(out))
        data = json.loads((out / "activities.json").read_text(encoding="utf-8"))
        self.assertEqual(data["count"], 1100)                                       # antes: 1000 y sin aviso
        self.assertTrue(all(len(a["description"]) <= publish_static.DESC_MAX + 1 for a in data["activities"]))
        self.assertTrue(all(a.get("description_truncated") for a in data["activities"]))
        self.assertLess((out / "activities.json").stat().st_size, 3_000_000)         # antes: ~13 MB con 1000 descripciones largas
        self.assertEqual(len(core.get_activities(limit=5000)), 1000)                 # la API pública sigue acotada


import re, subprocess, stat


class TestWorkflowStateRestoreIsSafe(unittest.TestCase):
    """El paso «Restaurar estado anterior» se ejecuta de verdad con un `gh` falso: si falla una descarga que SÍ debería
    funcionar, el trabajo debe abortar (continuar con una base vacía sobrescribiría el estado guardado)."""

    @staticmethod
    def restore_script():
        text = (ROOT / ".github" / "workflows" / "rua-agenda.yml").read_text(encoding="utf-8")
        m = re.search(r"- name: Restaurar estado anterior\n(?:.*\n)*?\s+run: \|\n((?:          .*\n|\n)+)", text)
        assert m, "no se encontró el paso de restauración"
        return "".join(line[10:] if line.strip() else line for line in m.group(1).splitlines(True))

    def run_with(self, mode):
        work = Path(tempfile.mkdtemp()); bin_ = work / "bin"; bin_.mkdir()
        fake = bin_ / "gh"
        fake.write_text("""#!/bin/bash
case "$1 $2" in
  "release view")
    [ "$FAKE_RELEASE" = "yes" ] || exit 1
    if [[ "$*" == *"--json assets"* ]]; then [ "$FAKE_ASSET" = "yes" ] && echo "rua.sqlite3"; exit 0; fi
    exit 0 ;;
  "release download")
    [ "$FAKE_DOWNLOAD" = "ok" ] || { echo "error de red" >&2; exit 1; }
    dir=""; while [ $# -gt 0 ]; do [ "$1" = "--dir" ] && dir="$2"; shift; done
    echo "DB" > "$dir/rua.sqlite3"; exit 0 ;;
esac
exit 0
""")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "GH_TOKEN": "x", **mode}
        r = subprocess.run(["bash", "-c", self.restore_script()], cwd=work, env=env, capture_output=True, text=True)
        return r, work

    def test_first_run_without_release_continues(self):
        r, work = self.run_with({"FAKE_RELEASE": "no", "FAKE_ASSET": "no", "FAKE_DOWNLOAD": "ok"})
        self.assertEqual(r.returncode, 0, r.stderr); self.assertFalse((work / "state" / "rua.sqlite3").exists())

    def test_existing_state_is_restored_with_a_backup_copy(self):
        r, work = self.run_with({"FAKE_RELEASE": "yes", "FAKE_ASSET": "yes", "FAKE_DOWNLOAD": "ok"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((work / "state" / "rua.sqlite3").exists()); self.assertTrue((work / "state" / "rua.prev.sqlite3").exists())

    def test_failed_download_of_existing_state_aborts_instead_of_starting_empty(self):
        r, work = self.run_with({"FAKE_RELEASE": "yes", "FAKE_ASSET": "yes", "FAKE_DOWNLOAD": "fail"})
        self.assertNotEqual(r.returncode, 0)                                   # antes: «|| echo» lo tapaba y se sobrescribía el estado
        self.assertFalse((work / "state" / "rua.sqlite3").exists())

    def test_release_without_database_yet_continues(self):
        r, _ = self.run_with({"FAKE_RELEASE": "yes", "FAKE_ASSET": "no", "FAKE_DOWNLOAD": "ok"})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_permissions_are_least_privilege_per_job(self):
        wf = (ROOT / ".github" / "workflows" / "rua-agenda.yml").read_text(encoding="utf-8")
        top = wf.split("jobs:")[0]
        self.assertIn("contents: read", top); self.assertNotIn("contents: write", top)
        self.assertIn("integrity_check", wf)

    def test_ntfy_server_must_be_https(self):
        for bad in ("http://evil.example", "file:///etc/passwd", "ftp://x"):
            r = subprocess.run([sys.executable, "-c", "import ci_notify"], cwd=ROOT, env={**os.environ, "NTFY_SERVER": bad, "RUA_DB": str(TMP / "x.sqlite3")},
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, bad)


class TestLndcCoverage(Base):
    """Caso real: «Los Niños del Caminito» (Vigo, MasterClub, 5-12-2026) no salía porque ninguna fuente activa lo listaba."""
    PAGE = lambda self, typ, name, desc="": f"""<script type="application/ld+json">{{"@type":"{typ}","name":"{name}","startDate":"{day(60)}T20:30:00+01:00",
       "description":"{desc}","location":{{"name":"Sala MasterClub","address":{{"addressLocality":"Vigo"}}}},"url":"https://t.example/e"}}</script>""".encode()
    GENERIC = {"name": "Entradas", "type": "jsonld", "model": "activity", "status": "unverified"}    # sin categoría base: web generalista

    def test_catalog_knows_the_group_even_without_the_word_rap(self):
        it = list(collector.read_jsonld(self.PAGE("MusicEvent", "LOS NIÑOS DEL CAMINITO - VIGO")))[0]
        ev, why = collector.to_activity(it, self.GENERIC)
        self.assertIsNotNone(ev, why); self.assertEqual(ev["municipality"], "Vigo"); self.assertIn("rap", ev["category_ids"])
        self.assertIn("musica", ev["category_ids"])                  # contexto musical por el tipo MusicEvent de schema.org

    def test_schema_type_gives_context_only_when_it_says_music(self):
        it = list(collector.read_jsonld(self.PAGE("Event", "Nadal Bus Vigo 2026/2027", "Autobús de Navidad con rap en la radio")))[0]
        ev, _ = collector.to_activity(it, self.GENERIC)
        self.assertNotIn("rap", ev["category_ids"])                  # «rap» suelto en la descripción de un evento no musical no cuenta
        theatre = list(collector.read_jsonld(self.PAGE("TheaterEvent", "Obra de teatro")))[0]
        self.assertEqual(theatre["category_hints"], ["teatro"])

    def test_alias_lndc_and_the_warning_about_rulo(self):
        self.assertIn("rap", cats(item("LNDC en concierto", "Sala X", "Vigo"))[0])
        # «Rulo» solo existe también como Rulo y la Contrabanda (rock): no debe disparar rap por sí solo
        self.assertNotIn("rap", cats(item("Rulo y la Contrabanda", "Auditorio", "Vigo"))[0])


# ================= Alcance por distancia (geo / relevance / recolector / avisos / exportación) =================
import geo, relevance
from datetime import date as _date


def reach_dir():
    """Config temporal «reach» (congelada en tests/fixtures): no depende de tu perfil real."""
    d = Path(tempfile.mkdtemp())
    for src_name, dst in (("instance_reach.json", "instance.json"), ("profile_reach.json", "profile.json"), ("categories.json", "categories.json"),
                          ("venues.json", "venues.json"), ("artists.json", "artists.json"), ("sources.json", "sources.json"), ("places.csv", "places.csv")):
        shutil.copyfile(FIX / src_name, d / dst)
    return d


class ReachBase(Base):
    def setUp(self):
        super().setUp()
        self.dir = reach_dir()
        self.p = mock.patch.object(core, "CONFIG_DIR", self.dir); self.p.start()
        collector._VENUES = None

    def tearDown(self):
        self.p.stop(); collector._VENUES = None

    def set_profile(self, **changes):
        prof = json.loads((self.dir / "profile.json").read_text(encoding="utf-8")); prof.update(changes)
        (self.dir / "profile.json").write_text(json.dumps(prof), encoding="utf-8")


class TestGeo(ReachBase):
    def test_gazetteer_covers_galicia_and_resolves_the_right_mos(self):
        by_key, _ = geo.load_places()
        self.assertGreaterEqual(len({p.name for p in by_key.values()}), 300)
        mos, vigo = geo.find_place("Mos"), geo.find_place("Vigo")
        self.assertEqual((mos.province, mos.source), ("Pontevedra", "manual"))
        self.assertLess(geo.haversine_km(vigo.lat, vigo.lon, mos.lat, mos.lon), 15)     # el Mos de Lugo estaría a ~140 km
        for n in ("O Porriño", "Porriño", "Cangas", "Ames", "Barbadás", "Redondela", "Nigrán"):
            self.assertIsNotNone(geo.find_place(n), n)

    def test_aliases_articles_and_provinces_in_names(self):
        self.assertEqual(geo.find_place("Orense").name, "Ourense")
        self.assertEqual(geo.find_place("Santiago").name, "Santiago de Compostela")
        self.assertEqual(geo.find_place("La Coruña").name, "A Coruña")
        self.assertEqual(geo.find_place("Vigo (Pontevedra)").name, "Vigo")
        self.assertEqual(geo.find_place("coruña").name, "A Coruña")
        self.assertIsNone(geo.find_place("Villa Inventada")); self.assertIsNone(geo.find_place(""))

    def test_known_distances_are_plausible(self):
        d = lambda a, b: geo.haversine_km(*[getattr(geo.find_place(x), k) for x in (a,) for k in ("lat", "lon")], *[getattr(geo.find_place(x), k) for x in (b,) for k in ("lat", "lon")])
        self.assertAlmostEqual(d("Vigo", "Santiago de Compostela"), 72, delta=6)
        self.assertAlmostEqual(d("Ourense", "Lugo"), 80, delta=8)
        self.assertAlmostEqual(d("Santiago de Compostela", "A Coruña"), 55, delta=6)
        self.assertEqual(d("Vigo", "Vigo"), 0)

    def test_scan_text_finds_the_real_place_in_an_address(self):
        self.assertEqual([p.name for p in geo.scan_text("Sala Queen, Avenida de Sanguiñeda 133, Mos")], ["Mos"])
        self.assertEqual([p.name for p in geo.scan_text("Auditorio, Vigo y Santiago de Compostela")], ["Vigo", "Santiago de Compostela"])
        self.assertEqual([p.name for p in geo.scan_text("Santiago de Compostela")], ["Santiago de Compostela"])   # no también «Santiago»

    def test_validate_reach_rejects_bad_configs(self):
        ok = {"anchors": [{"place": "Vigo", "km": 25}]}
        self.assertEqual(core.validate_reach(ok)["tiers"]["followed"], 250.0)
        for bad in ({}, {"anchors": []}, {"anchors": [{"place": "Vigo", "km": 0}]}, {"anchors": [{"place": "", "km": 5}]},
                    {**ok, "tiers": {"raro": 1}}, {**ok, "seasons": [{"months": [13], "factor": 1}]}, {**ok, "seasons": [{"months": [1], "factor": 0}]},
                    {**ok, "mode": "no-existe"}, {"anchors": [{"place": "Vigo", "km": 5, "modes": ["x"]}]}, {**ok, "ingest_km": -1}, "texto"):
            with self.assertRaises(ValueError, msg=str(bad)): core.validate_reach(bad)
        with self.assertRaises(ValueError): core.validate_follow(["ok", 5])
        self.assertEqual(core.validate_follow(["A", {"name": "B", "aliases": ["b"]}]), [{"name": "A", "aliases": []}, {"name": "B", "aliases": ["b"]}])


class TestReachAssessment(ReachBase):
    def reach(self, month=12, mode=None):
        return geo.Reach.from_profile(core.get_profile(), today=_date(2026, month, 5), mode=mode)

    def a(self, R, place, tier):
        p = geo.find_place(place); return R.assess(p.lat, p.lon, tier)

    def test_winter_shrinks_the_radius_but_close_towns_still_count(self):
        winter, summer = self.reach(12), self.reach(7)
        self.assertAlmostEqual(winter.factor, 0.7); self.assertEqual(summer.factor, 1.0)
        mos = self.a(winter, "Mos", "affine")
        self.assertTrue(mos["in_reach"]); self.assertEqual(mos["anchor"], "Vigo"); self.assertLess(mos["distance_km"], 15)
        verin_w, verin_s = self.a(winter, "Verín", "affine"), self.a(summer, "Verín", "affine")
        self.assertFalse(verin_w["in_reach"] and verin_s["in_reach"])      # ~56 km de Ourense: fuera de 25 km en cualquier época
        self.assertEqual(verin_w["anchor"], "Ourense")

    def test_followed_artists_go_far_and_discovery_is_stricter(self):
        R = self.reach(12)
        self.assertTrue(self.a(R, "Ferrol", "followed")["in_reach"])                 # lejos, pero lo sigues
        self.assertFalse(self.a(R, "Ferrol", "affine")["in_reach"])
        self.assertLess(self.a(R, "Pontevedra", "discover")["allowed_km"], self.a(R, "Pontevedra", "affine")["allowed_km"])

    def test_escapada_mode_adds_a_coruna_and_widens_everything(self):
        normal, escapada = self.reach(7), self.reach(7, "escapada")
        self.assertNotIn("A Coruña", [x["name"] for x in normal.active()]); self.assertIn("A Coruña", [x["name"] for x in escapada.active()])
        self.assertFalse(self.a(normal, "Betanzos", "affine")["in_reach"])           # ~50 km de A Coruña y de Santiago
        self.assertTrue(self.a(escapada, "A Coruña", "affine")["in_reach"])
        self.assertEqual(escapada.mode_factor, 2.0)
        self.assertEqual(self.reach(7, "no-existe").mode, "normal")                  # un modo desconocido no rompe nada

    def test_distances_to_every_anchor_are_exported_even_if_inactive(self):
        R = self.reach(7); p = geo.find_place("Vigo")
        self.assertEqual(set(R.distances(p.lat, p.lon)), {"Ourense", "Vigo", "Santiago de Compostela", "Lugo", "A Coruña"})
        self.assertEqual(R.distances(p.lat, p.lon)["Vigo"], 0.0)

    def test_ingest_gate_uses_all_anchors(self):
        R = self.reach(7)
        for place in ("Ribadavia", "Ferrol", "Mos"): self.assertTrue(R.ingest_ok(*[getattr(geo.find_place(place), k) for k in ("lat", "lon")]), place)
        small = geo.Reach({**core.get_profile()["reach"], "ingest_km": 30}, today=_date(2026, 7, 5))
        self.assertFalse(small.ingest_ok(*[getattr(geo.find_place("Ribadeo"), k) for k in ("lat", "lon")]))     # ~75 km de Lugo
        self.assertTrue(small.ingest_ok(*[getattr(geo.find_place("Ferrol"), k) for k in ("lat", "lon")]))       # Ferrol está a ~20 km de A Coruña


class TestRelevance(ReachBase):
    def act(self, title, municipality="Vigo", cats_=("musica",), venue="Sala Rouge", **kw):
        return {"id": 1, "title": title, "municipality": municipality, "category_ids": list(cats_), "venue": venue, "entities": [], **kw}

    def tier(self, act):
        prof = core.get_profile()
        return relevance.tier_for(act, prof, {}, {"rap": "Rap y hip-hop"})

    def test_followed_by_title_alias_and_entity_but_not_by_description(self):
        self.assertEqual(self.tier(self.act("Hard GZ en concierto"))[0], "followed")
        self.assertEqual(self.tier(self.act("LNDC + Javi Bambini"))[0], "followed")                       # alias
        self.assertEqual(self.tier(self.act("Noche de trap", entities=[{"name": "Hard GZ"}]))[0], "followed")
        self.assertIsNone(self.tier(self.act("Noche de jazz", description="Con invitado especial Hard GZ"))[0])
        self.assertEqual(self.tier(self.act("Hard GZ", cats_=("rap",)))[1], ["Sigues a Hard GZ"])        # el seguido gana a «afín»

    def test_affine_by_category_with_a_readable_reason(self):
        tier, why = self.tier(self.act("Noche de trap", cats_=("musica", "rap")))
        self.assertEqual((tier, why), ("affine", ["Te interesa: Rap y hip-hop"]))
        self.assertIsNone(self.tier(self.act("Concierto de pop"))[0])

    def test_discover_learns_which_venues_host_what_you_like(self):
        for i, (title, cats_) in enumerate((("Rap uno", ["musica", "rap"]), ("Rap dos", ["musica", "rap"]), ("Rock uno", ["musica"]), ("Pop uno", ["musica"]))):
            core.upsert_activity({"title": f"{title} sala-afin {i}", "municipality": "Vigo", "venue": "Sala Afín Test, Vigo", "starts_at": day(200 + i), "category_ids": cats_})
        stats = relevance.venue_history(core.get_profile())
        self.assertEqual(stats["sala afin test"], (4, 2))                                                  # 50 % ≥ 30 % y ≥ 3 actos
        unknown = self.act("Grupo desconocido", venue="Sala Afín Test, Vigo")
        tier, why = relevance.tier_for(unknown, core.get_profile(), stats, {})
        self.assertEqual(tier, "discover"); self.assertIn("2 de 4", why[0])
        self.assertIsNone(relevance.tier_for(self.act("Otro", venue="Sala Rara"), core.get_profile(), stats, {})[0])
        self.assertIsNone(relevance.tier_for(self.act("Teatro", cats_=("teatro",), venue="Sala Afín Test, Vigo"), core.get_profile(), stats, {})[0])  # no es música

    def test_enrich_adds_distance_anchor_and_reach(self):
        out = relevance.enrich([self.act("Hard GZ", municipality="Mos"), self.act("Rap en Ferrol", municipality="Ferrol", cats_=("rap",)),
                                self.act("Pop en Vigo"), self.act("Hard GZ lejos", municipality="Sitio Inventado")], core.get_profile(), today=_date(2026, 12, 5))
        mos, ferrol, pop, unknown = out
        self.assertEqual((mos["tier"], mos["in_reach"], mos["anchor"]), ("followed", True, "Vigo")); self.assertEqual(set(mos["dist"]), {"Ourense", "Vigo", "Santiago de Compostela", "Lugo", "A Coruña"})
        self.assertEqual((ferrol["tier"], ferrol["in_reach"]), ("affine", False))                           # afín pero a ~110 km de cualquier ancla
        self.assertIsNone(pop["tier"])
        self.assertEqual((unknown["tier"], unknown["in_reach"], unknown["lat"]), ("followed", True, None))   # sin coordenadas: solo si lo sigues
        self.assertFalse(relevance.enrich([self.act("Rap", municipality="Sitio Inventado", cats_=("rap",))], core.get_profile())[0]["in_reach"])

    def test_profiles_without_reach_keep_the_old_behaviour(self):
        self.set_profile(reach=None)
        out = relevance.enrich([self.act("Cualquiera", municipality="Ferrol")], core.get_profile())[0]
        self.assertTrue(out["in_reach"]); self.assertIsNone(out["distance_km"])


class TestCollectorReachMode(ReachBase):
    SRC = {"name": "T", "type": "ics", "model": "activity", "status": "announced", "default_category": "cultura"}

    def it(self, title, place="", city="", **kw):
        return {"title": title, "text": "", "place": place, "city": city, "date": day(60), "url": "", **kw}

    def go(self, *a, **kw):
        return collector.to_activity(self.it(*a, **kw), self.SRC)

    def test_nearby_towns_are_accepted_and_sala_queen_is_no_longer_lost(self):
        ev, why = self.go("Hard GZ", "Sala Queen")                         # antes: «Sala Queen está en Mos (fuera de ámbito)»
        self.assertIsNotNone(ev, why); self.assertEqual(ev["municipality"], "Mos")
        ev, why = self.go("Concerto", "Museo - Ribadavia", "Ribadavia")
        self.assertEqual(ev["municipality"], "Ribadavia")
        ev, _ = self.go("Rap", "Sala Pelicano")                            # A Coruña: entra al ingreso aunque no sea ancla activa
        self.assertEqual(ev["municipality"], "A Coruña")

    def test_unknown_or_ambiguous_places_are_rejected_with_a_reason(self):
        self.assertEqual(self.go("X", "Sala rara", "Villa Inventada")[1], "lugar desconocido (Villa Inventada)")
        self.assertEqual(self.go("X", "Madrid", "Madrid")[1], "lugar desconocido (Madrid)")                 # fuera de Galicia: sin coordenadas
        self.assertEqual(self.go("X", "Entre Vigo y Santiago de Compostela")[1], "localidad ambigua")

    def test_a_followed_artist_compensates_for_distance_beyond_the_ingest_gate(self):
        self.set_profile(reach={**core.get_profile()["reach"], "ingest_km": 30})
        ev, why = self.go("Rap en Ribadeo", "Teatro", "Ribadeo")           # ~75 km de Lugo, más allá de los 30 km de ingreso
        self.assertIn("queda fuera del alcance máximo", why)
        ev, why = self.go("Hard GZ en Ribadeo", "Teatro", "Ribadeo")
        self.assertIsNotNone(ev, why)

    def test_reach_mode_requires_a_reach_section(self):
        self.set_profile(reach=None)
        self.assertEqual(self.go("X", "Sala", "Vigo")[1], "geographic_mode «reach» requiere profile.json › reach")

    def test_local_mode_is_unchanged(self):
        inst = json.loads((self.dir / "instance.json").read_text(encoding="utf-8")); inst["geographic_mode"] = "local"; inst["municipalities"] = ["Vigo"]
        (self.dir / "instance.json").write_text(json.dumps(inst), encoding="utf-8")
        self.assertIsNotNone(self.go("X", "Sala", "Vigo")[0]); self.assertIn("fuera de ámbito", self.go("X", "Sala", "Ribadavia")[1])

    def test_unknown_places_are_summarised_in_the_run_log(self):
        srcs = [{"name": "Lugares", "type": "ics", "model": "activity", "url": "https://x.example/a", "enabled": True, "default_category": "cultura"}]
        (self.dir / "sources.json").write_text(json.dumps(srcs))
        items = [self.it("A", "S", "Villa Inventada"), self.it("B", "S", "Villa Inventada"), self.it("C", "S", "Otra Villa")]
        out = io.StringIO()
        with mock.patch.object(collector, "collect", lambda s: iter(items)), contextlib.redirect_stdout(out): collector.run()
        self.assertIn("lugares sin coordenadas", out.getvalue()); self.assertIn("Villa Inventada (2)", out.getvalue())


class TestReachNotificationsAndExport(ReachBase):
    def new(self, title, municipality, cats_, d=None, **kw):
        return core.upsert_activity({"title": title, "municipality": municipality, "starts_at": d or day(130), "category_ids": list(cats_), **kw})[0]

    def run_notify(self):
        sent = []
        with mock.patch.object(push, "_send", lambda p: sent.append(p) or (1, 0)), mock.patch.object(push, "available", lambda: True), contextlib.redirect_stdout(io.StringIO()):
            push.notify_activities()
        return sent

    def test_alerts_follow_tier_and_reach_and_carry_distance_and_reason(self):
        with core.connect() as db: db.execute("UPDATE activities SET notified_at='x'")           # lo anterior ya está avisado
        self.new("Hard GZ Mos Aviso", "Mos", ["musica"]); self.new("Rap Verín Aviso", "Verín", ["musica", "rap"])
        self.new("Rap Vigo Aviso", "Vigo", ["musica", "rap"]); self.new("Hard GZ Ferrol Aviso", "Ferrol", ["musica"]); self.new("Pop Vigo Aviso", "Vigo", ["musica"])
        sent = self.run_notify()
        text = " | ".join(p["title"] + " " + p["body"] for p in sent)
        self.assertIn("Hard GZ Mos Aviso", text); self.assertIn("Rap Vigo Aviso", text); self.assertIn("Hard GZ Ferrol Aviso", text)   # sigues / afín cercano / sigues lejos
        self.assertNotIn("Rap Verín Aviso", text)                                                  # afín pero a ~56 km: fuera de alcance
        self.assertNotIn("Pop Vigo Aviso", text)                                                   # ni afín ni seguido
        self.assertRegex(text, r"Vigo · \d{4}-\d{2}-\d{2} · \d+ km · Sigues a|Mos · \d{4}-\d{2}-\d{2} · \d+ km · Sigues a Hard GZ")
        self.assertEqual(self.run_notify(), [])                                                    # no repite

    def test_discover_tier_is_silent_unless_you_ask_for_it(self):
        self.assertEqual(core.get_profile()["notify_tiers"], ["followed", "affine"])
        self.set_profile(notify_tiers=[])
        with contextlib.redirect_stdout(io.StringIO()) as out: push.notify_activities()
        self.assertIn("notify_tiers vacío", out.getvalue())

    def test_export_has_reach_fields_hides_other_tiers_and_publishes_the_profile(self):
        self.new("Hard GZ Export", "Mos", ["musica"]); self.new("Pop Export", "Vigo", ["musica"]); self.new("Rap Export", "Vigo", ["musica", "rap"])
        out = TMP / f"site-reach-{id(self)}"
        with contextlib.redirect_stdout(io.StringIO()): publish_static.build(str(out))
        data = json.loads((out / "activities.json").read_text(encoding="utf-8"))
        titles = {a["title"]: a for a in data["activities"]}
        self.assertNotIn("Pop Export", titles)                                                      # show_others=false: sin nivel de interés no se publica
        hard = titles["Hard GZ Export"]
        self.assertEqual((hard["tier"], hard["highlight"], hard["why"]), ("followed", True, ["Sigues a Hard GZ"]))
        self.assertEqual(set(hard["dist"]), {"Ourense", "Vigo", "Santiago de Compostela", "Lugo", "A Coruña"}); self.assertLess(hard["dist"]["Vigo"], 15)
        self.assertTrue(all(k not in hard for k in ("fingerprint", "created_at")))
        prof = json.loads((out / "profile.json").read_text(encoding="utf-8"))
        self.assertEqual(prof["follow"], ["Hard GZ", "Los Niños del Caminito"])
        self.assertEqual([a["name"] for a in prof["reach"]["anchors"]], ["Ourense", "Vigo", "Santiago de Compostela", "Lugo", "A Coruña"])
        self.assertIn("escapada", prof["reach"]["modes"]); self.assertIn(prof["reach"]["factor_now"], (0.7, 1.0))
        feed = (out / "feed.xml").read_text(encoding="utf-8")
        self.assertIn("Hard GZ Export", feed); self.assertNotIn("Pop Export", feed)

    def test_export_without_reach_is_unchanged(self):
        self.set_profile(reach=None)
        self.new("Sin alcance Export", "Vigo", ["cultura"])
        out = TMP / f"site-noreach-{id(self)}"
        with contextlib.redirect_stdout(io.StringIO()): publish_static.build(str(out))
        prof = json.loads((out / "profile.json").read_text(encoding="utf-8")); self.assertIsNone(prof["reach"])
        self.assertIn("Sin alcance Export", [a["title"] for a in json.loads((out / "activities.json").read_text(encoding="utf-8"))["activities"]])


class TestConfigureReach(Base):
    def setUp(self):
        super().setUp()
        self.conf = reach_dir(); self.p = mock.patch.object(core, "CONFIG_DIR", self.conf); self.p.start()

    def tearDown(self): self.p.stop()

    def run_cfg(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as out: configure.main(list(argv))
        return out.getvalue()

    def test_anchors_and_follow_are_written_and_validated(self):
        out = self.run_cfg("--anchors", "Lugo:30,Ourense:20", "--follow", "Artista Uno,Artista Dos")
        prof = core.get_profile()
        self.assertEqual([(a["place"], a["km"]) for a in prof["reach"]["anchors"]], [("Lugo", 30.0), ("Ourense", 20.0)])
        self.assertEqual([f["name"] for f in prof["follow"]], ["Artista Uno", "Artista Dos"])
        self.assertEqual(prof["reach"]["modes"]["escapada"], 2.0)          # lo demás del alcance se conserva
        self.assertEqual(core.get_instance_config()["geographic_mode"], "reach"); self.assertNotIn("AVISO", out)

    def test_unknown_anchor_place_is_warned_not_silently_accepted(self):
        self.assertIn("Villa Inventada", self.run_cfg("--anchors", "Villa Inventada:20"))

    def test_bad_anchor_syntax_fails_and_no_reach_goes_back(self):
        for bad in ("Vigo", "Vigo:abc", "Vigo:0", ":25", " , "):
            with self.assertRaises(SystemExit, msg=bad): self.run_cfg("--anchors", bad)
        with self.assertRaises(SystemExit): self.run_cfg("--anchors", "Vigo:20", "--no-reach")
        self.run_cfg("--no-reach")
        self.assertIsNone(core.get_profile()["reach"]); self.assertEqual(core.get_instance_config()["geographic_mode"], "local")


class TestLiveReachConfig(Base):
    def test_anchors_of_the_real_profile_exist_in_the_gazetteer(self):
        with mock.patch.object(core, "CONFIG_DIR", ROOT):
            prof = core.get_profile()
            if not prof["reach"]: self.skipTest("el perfil real no usa alcance por distancia")
            missing = [a["place"] for a in prof["reach"]["anchors"] if geo.find_place(a["place"]) is None]
        self.assertEqual(missing, [], f"anclas sin coordenadas en places.csv: {missing}")

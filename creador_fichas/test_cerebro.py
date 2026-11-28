"""Pruebas del puente con BrainSpark (segundo cerebro)."""
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import cerebro
import servidor_codex as app

HERE = Path(__file__).resolve().parent


class FakeReply(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class CerebroTests(unittest.TestCase):
    def test_notas_en_el_vault_sin_tocar_las_ajenas(self):
        with tempfile.TemporaryDirectory() as vault:
            folder = Path(vault, "Projects", "Pasteleria")
            folder.mkdir(parents=True)
            (folder / "Mi nota.md").write_text("escrita a mano", encoding="utf-8")
            (folder / "Vieja.md").write_text("---\n" + cerebro.MARK + "\n---\nficha borrada", encoding="utf-8")
            with patch.dict(os.environ, {"BRAINSPARK_VAULT": vault}):
                first = cerebro.sync_vault()
                again = cerebro.sync_vault()
            self.assertTrue(first["ok"])
            self.assertEqual(first["notas"], len(cerebro.recipes()) + 1)
            self.assertEqual(first["retiradas"], 1)
            self.assertEqual(again["cambiadas"], 0)
            self.assertTrue((folder / "Mi nota.md").exists())
            self.assertFalse((folder / "Vieja.md").exists())
            r = cerebro.recipes()[0]
            note = next(folder.glob(f"Pastelería {r['id']} *.md")).read_text(encoding="utf-8")
            self.assertIn("#pasteleria", note[:200])
            first_component = r["componentes"][0]["nombre"]
            self.assertIn(first_component, note[:1500])

    def test_sin_vault_no_crea_nada(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"BRAINSPARK_VAULT": str(Path(tmp, "no_existe"))}):
            self.assertFalse(cerebro.sync_vault()["ok"])
            self.assertFalse(Path(tmp, "no_existe").exists())

    def test_pregunta_lleva_contexto_de_la_ficha(self):
        r = cerebro.recipes()[0]
        sent = {}

        def opener(request, timeout):
            sent.update(json.loads(request.data))
            sent["url"] = request.full_url
            return FakeReply(json.dumps({"answer": "Baja la temperatura.", "routed_to": "conversation"}).encode())

        out = cerebro.ask("¿Más brillo?", r["id"], opener=opener)
        self.assertEqual(out["respuesta"], "Baja la temperatura.")
        self.assertTrue(sent["url"].endswith("/api/pasteleria/asistente"))   # ruta corta, sin el camino pesado
        self.assertEqual(sent["mensaje"], "¿Más brillo?")
        self.assertIn(r["id"], sent["sistema"])
        sent.clear()
        cerebro.ask("revisa el glaseado", r["id"], deep=True, opener=opener)
        self.assertTrue(sent["url"].endswith("/api/chat"))
        self.assertTrue(sent["message"].startswith("piensa: "))
        deep = cerebro.build_message("revisa el glaseado", deep=True)
        self.assertTrue(deep.startswith("piensa: "))
        with self.assertRaises(ValueError):
            cerebro.build_message("   ")
        with self.assertRaises(ValueError):
            cerebro.build_message("hola", "../x")

    def test_investigar_y_avisar(self):
        def opener(request, timeout):
            if request.full_url.endswith("/api/pasteleria/investiga"):
                return FakeReply(json.dumps({"ok": True, "answer": "24,90 €/kg [1].", "fuentes": [
                    {"n": 1, "titulo": "Tienda", "url": "https://t.example"}, {"n": 2, "titulo": "Mala", "url": "javascript:alert(1)"}]}).encode())
            return FakeReply(json.dumps({"ok": False, "reason": "no configured notification channel"}).encode())
        out = cerebro.investigar("precio pistacho", opener=opener)
        self.assertEqual(out["respuesta"], "24,90 €/kg [1].")
        self.assertEqual([f["url"] for f in out["fuentes"]], ["https://t.example"])
        aviso = cerebro.avisar("Bizcocho listo", opener=opener)
        self.assertFalse(aviso["ok"])
        self.assertIn("WhatsApp", aviso["motivo"])
        with self.assertRaises(ValueError):
            cerebro.investigar("  ")

    def test_brainspark_apagado_da_error_claro(self):
        def opener(request, timeout):
            raise OSError("refused")
        with self.assertRaises(RuntimeError) as ctx:
            cerebro.ask("hola", opener=opener)
        self.assertIn("BrainSpark.bat", str(ctx.exception))

    def test_servidor_mcp(self):
        lines = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "ver_ficha", "arguments": {"id": cerebro.recipes()[0]["id"]}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "ver_ficha", "arguments": {"id": "NO-EXISTE"}}},
        ]
        proc = subprocess.run([sys.executable, str(HERE / "mcp_pasteleria.py")], cwd=HERE,
                              input="\n".join(json.dumps(x) for x in lines) + "\n",
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        replies = {r["id"]: r for r in map(json.loads, proc.stdout.splitlines())}
        self.assertEqual(set(replies), {1, 2, 3, 4})
        tools = replies[2]["result"]["tools"]
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))
        self.assertIn("buscar_fichas", {t["name"] for t in tools})
        self.assertFalse(replies[3]["result"]["isError"])
        self.assertTrue(replies[4]["result"]["isError"])


class CerebroRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-cerebro"
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, body, token="token-cerebro"):
        request = Request(self.base + "/api/cerebro/preguntar", data=json.dumps(body).encode(), method="POST",
                          headers={"Content-Type": "application/json", "X-Bobmoulds-Token": token,
                                   "Origin": "http://127.0.0.1:8765"})
        return urlopen(request, timeout=10)

    def test_token_y_respuesta(self):
        with self.assertRaises(HTTPError) as ctx:
            self.post({"pregunta": "hola"}, token="malo")
        self.assertEqual(ctx.exception.code, 403)
        with patch.object(cerebro, "ask", return_value={"respuesta": "ok", "ruta": "x"}) as ask:
            reply = json.loads(self.post({"pregunta": "hola", "ficha": cerebro.recipes()[0]["id"], "a_fondo": True}).read())
        self.assertEqual(reply["respuesta"], "ok")
        self.assertTrue(ask.call_args[0][3])
        with patch.object(cerebro, "ask", side_effect=RuntimeError("BrainSpark no responde")):
            with self.assertRaises(HTTPError) as ctx:
                self.post({"pregunta": "hola"})
        self.assertEqual(ctx.exception.code, 502)

    def test_catalogo_lleva_boton_y_token(self):
        page = urlopen(self.base + "/catalogo", timeout=15).read().decode("utf-8")
        self.assertIn('id="brain-open"', page)
        self.assertIn('content="token-cerebro"', page)
        self.assertNotIn("__CEREBRO_TOKEN__", page)


if __name__ == "__main__":
    unittest.main()

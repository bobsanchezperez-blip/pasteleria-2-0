import tempfile
import unittest
from pathlib import Path

import portal_compartido as portal


class PortalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = portal.AccessStore(Path(self.tmp.name) / "access.sqlite3")

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def test_password_scrypt_y_rechazo(self):
        encoded = portal.password_hash("contraseña-segura-123")
        self.assertTrue(portal.password_matches("contraseña-segura-123", encoded))
        self.assertFalse(portal.password_matches("otra-contraseña", encoded))
        self.assertNotIn("contraseña-segura-123", encoded)

    def test_usuario_y_sesion_caducable(self):
        user_id = self.store.create_user("chef", "contraseña-segura-123", "editor")
        self.assertIsNotNone(self.store.authenticate("chef", "contraseña-segura-123"))
        token, csrf = self.store.create_session(user_id)
        session = self.store.session(token)
        self.assertEqual(session["role"], "editor")
        self.assertEqual(session["csrf"], csrf)
        self.assertIsNone(self.store.session("token-falso"))

    def test_cambio_de_contrasena_conserva_usuario(self):
        user_id = self.store.create_user("chef", "contraseña-segura-123", "editor")
        self.store.change_password(user_id, "contraseña-nueva-456")
        self.assertIsNone(self.store.authenticate("chef", "contraseña-segura-123"))
        self.assertEqual(self.store.authenticate("chef", "contraseña-nueva-456")["role"], "editor")

    def test_recuperacion_de_admin_no_crea_otra_cuenta(self):
        self.store.create_user("admin", "contraseña-segura-123", "admin")
        self.store.change_admin_password("contraseña-nueva-789")
        self.assertIsNone(self.store.authenticate("admin", "contraseña-segura-123"))
        self.assertEqual(self.store.authenticate("admin", "contraseña-nueva-789")["role"], "admin")
        self.assertEqual(self.store.user_count(), 1)

    def test_invitacion_un_solo_uso_y_roles_limitados(self):
        admin = self.store.create_user("admin", "contraseña-segura-123", "admin")
        token = self.store.create_invite(admin, "viewer")
        self.store.accept_invite(token, "invitado", "otra-contraseña-123")
        self.assertEqual(self.store.authenticate("invitado", "otra-contraseña-123")["role"], "viewer")
        with self.assertRaises(ValueError):
            self.store.accept_invite(token, "segundo", "otra-contraseña-456")
        with self.assertRaises(ValueError):
            self.store.create_invite(admin, "admin")

    def test_usuario_duplicado_y_contraseña_corta(self):
        self.store.create_user("chef", "contraseña-segura-123", "viewer")
        with self.assertRaises(ValueError):
            self.store.create_user("chef", "contraseña-segura-456", "viewer")
        with self.assertRaises(ValueError):
            self.store.create_user("otro", "corta", "viewer")

    def test_codigo_invitacion_acepta_codigo_o_enlace(self):
        token = "aB_9-" + "x" * 38
        self.assertEqual(portal.invitation_token(token), token)
        self.assertEqual(portal.invitation_token("https://ejemplo.test/invite/" + token), token)
        with self.assertRaises(ValueError):
            portal.invitation_token("codigo corto")

    def test_catalogo_contiene_punto_de_inyeccion_de_perfil(self):
        shell = (Path(__file__).parent / "CATALOGO_LOCAL.html").read_text(encoding="utf-8")
        self.assertIn("<!--__PROFILE_CONTROL__-->", shell)


if __name__ == "__main__":
    unittest.main()

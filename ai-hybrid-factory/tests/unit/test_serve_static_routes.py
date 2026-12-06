import http.client
import os
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "scripts" / "serve-static.mjs"


class StaticRouteTests(unittest.TestCase):
    def test_extensionless_routes_validate_paths_and_reject_sibling_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dist = root / "dist"
            sibling = root / "dist-neighbor"
            dist.mkdir()
            sibling.mkdir()
            (dist / "studio").mkdir()
            (dist / "studio" / "nested.txt").write_text("route directory exists")
            (dist / "index.html").write_text("<title>Home</title>")
            (dist / "login.html").write_text("<title>Login route</title>")
            (dist / "studio.html").write_text("<title>Studio route</title>")
            (sibling / "secret.txt").write_text("must not be served")
            symlink_supported = True
            try:
                (dist / "linked-secret.txt").symlink_to(sibling / "secret.txt")
            except OSError:
                symlink_supported = False
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            env = {**os.environ, "PORT": str(port), "HOST": "127.0.0.1", "FRONTEND_DIST_DIR": str(dist)}
            server = subprocess.Popen(["node", str(SERVER)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                for _ in range(40):
                    try:
                        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
                        conn.request("GET", "/health")
                        conn.getresponse().read()
                        conn.close()
                        break
                    except OSError:
                        time.sleep(0.05)
                else:
                    self.fail("serve-static.mjs did not start")

                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                conn.request("GET", "/login")
                route = conn.getresponse()
                self.assertEqual(route.status, 200)
                self.assertIn("Login route", route.read().decode())
                conn.close()

                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                conn.request("GET", "/studio")
                route = conn.getresponse()
                self.assertEqual(route.status, 200)
                self.assertIn("Studio route", route.read().decode())
                conn.close()

                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                conn.request("GET", "/%2e%2e%2fdist-neighbor/secret.txt")
                traversal = conn.getresponse()
                self.assertEqual(traversal.status, 403)
                conn.close()

                if symlink_supported:
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                    conn.request("GET", "/linked-secret.txt")
                    linked = conn.getresponse()
                    self.assertEqual(linked.status, 403)
                    conn.close()

                    (dist / "index.html").rename(dist / "index.backup.html")
                    (dist / "index.html").symlink_to(sibling / "secret.txt")
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                    conn.request("GET", "/missing-route")
                    fallback = conn.getresponse()
                    self.assertEqual(fallback.status, 403)
                    conn.close()

                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                conn.request("GET", "/%ZZ")
                malformed = conn.getresponse()
                self.assertEqual(malformed.status, 400)
                conn.close()

                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                conn.request("GET", "/health")
                self.assertEqual(conn.getresponse().status, 200)
                conn.close()
            finally:
                server.terminate()
                server.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock
from urllib.parse import parse_qsl, unquote, urlsplit

import vehicleimagery
from vehicleimagery import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    VehicleImagery,
)

GOLF = {
    "id": 943320027,
    "brand": "Volkswagen",
    "model": "Golf",
    "year": 2024,
    "variant": "Hatchback",
    "trim": "Life",
}
PATH = "/api/Volkswagen/Golf/2024/Hatchback/Life"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        path, query = unquote(url.path), dict(parse_qsl(url.query))
        self.server.seen.append((self.path, dict(self.headers.items())))
        if self.server.failures:
            return self.answer(self.server.failures.pop(0), {"error": "Try again"})
        if self.headers["x-api-key"] != "test-key":
            return self.answer(401, {"error": "Invalid API Key"})
        image = {
            **GOLF,
            "view": "front_left",
            "settings": query,
            "image_url": "https://cdn.example/golf.webp",
        }
        answers = {
            "/api/brands": {"brands": ["Land Rover", "Volkswagen"]},
            "/api/Land Rover": [{"brand": "Land Rover", "models": ["Defender", "Range Rover Sport"]}],
            "/api/Volkswagen/Golf": [{"years": [2019, 2024]}],
            "/api/Volkswagen/Golf/2024": [{"variants": ["Hatchback"]}],
            "/api/Volkswagen/Golf/2024/Hatchback": [{"trims": ["Life", "Base"]}],
            PATH: [{**GOLF, "views": {"front": True, "front_left": True, "rear": False}}],
            PATH + "/colors": [{"colors": ["default", "Arctic White"]}],
            PATH + "/features": [{"features": {"shadow": True}}],
            PATH + "/all": [{**GOLF, "colors": ["default"]}],
            PATH + "/front_left": [image],
            "/api/Volkswagen/Golf/image": [image],
            "/api/id/943320027/rear": [{**image, "view": "rear"}],
            "/api/search": {"results": [{"brand": "Volkswagen", "model": "Golf", "score": 0.9}]},
            "/api/colors": {
                "colors": [{"color_id": 0, "color_name": "default", "color_make": "Vehicleimagery"}]
            },
            "/api/errornotes": {"errornotes": {"F04": "Requested color not found"}},
            "/api/me": {"access": "all"},
        }
        if path in answers:
            return self.answer(200, answers[path])
        if path.startswith("/api/Volkswagen/"):
            missing = {
                "error": "No data found",
                "not_found": "model",
                "alternatives": {"models": ["Golf", "Polo"]},
            }
            return self.answer(404, missing)
        if path == "/api/Porsche":
            return self.answer(403, {"error": "Brand not allowed"})
        self.answer(400, "not an object")

    def answer(self, status, body):
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *args):
        pass


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.server.seen, self.server.failures = [], []
        threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.vi = VehicleImagery("test-key", base_url=self.url)
        pause = mock.patch("time.sleep")
        self.sleep = pause.start()
        self.addCleanup(pause.stop)

    def test_catalog(self):
        self.assertEqual(self.vi.brands(), ["Land Rover", "Volkswagen"])
        self.assertEqual(self.vi.models("Land Rover"), ["Defender", "Range Rover Sport"])
        self.assertEqual(self.server.seen[-1][0], "/api/Land%20Rover")
        self.assertEqual(self.vi.years("Volkswagen", "Golf"), [2019, 2024])
        self.assertEqual(self.vi.variants("Volkswagen", "Golf", 2024), ["Hatchback"])
        self.assertEqual(self.vi.trims("Volkswagen", "Golf", 2024, "Hatchback"), ["Life", "Base"])
        car = ("Volkswagen", "Golf", 2024, "Hatchback", "Life")
        self.assertEqual(self.vi.views(*car), ["front", "front_left"])
        self.assertEqual(self.vi.colors(*car), ["default", "Arctic White"])
        self.assertEqual(self.vi.features(*car), {"shadow": True})
        self.assertEqual(self.vi.car(*car)["id"], 943320027)

    def test_images(self):
        car = ("Volkswagen", "Golf", 2024, "Hatchback", "Life")
        image = self.vi.image(*car, color="Arctic White", shadow=True, width=1200, ratio=None)
        self.assertEqual(image["image_url"], "https://cdn.example/golf.webp")
        self.assertEqual(image["settings"], {"color": "Arctic White", "shadow": "true", "width": "1200"})
        self.assertIn("color=Arctic%20White", self.server.seen[-1][0])
        self.assertEqual(self.vi.model_image("Volkswagen", "Golf")["year"], 2024)
        self.assertEqual(self.vi.image_by_id(943320027, "rear")["view"], "rear")

    def test_reference_data(self):
        self.assertEqual(self.vi.search("glof", limit=1)[0]["model"], "Golf")
        self.assertEqual(self.server.seen[-1][0], "/api/search?q=glof&limit=1")
        self.assertEqual(self.vi.all_colors()[0]["color_id"], 0)
        self.assertIn("F04", self.vi.error_notes())
        self.assertEqual(self.vi.me(), {"access": "all"})

    def test_headers(self):
        self.vi.brands()
        headers = {name.lower(): value for name, value in self.server.seen[-1][1].items()}
        self.assertEqual(headers["x-api-key"], "test-key")
        self.assertEqual(headers["user-agent"], f"vehicleimagery-python/{vehicleimagery.__version__}")

    def test_not_found_names_the_alternatives(self):
        with self.assertRaises(NotFoundError) as caught:
            self.vi.years("Volkswagen", "Gulf")
        self.assertEqual(caught.exception.not_found, "model")
        self.assertEqual(caught.exception.alternatives, ["Golf", "Polo"])
        self.assertEqual(caught.exception.status, 404)
        self.assertEqual(len(self.server.seen), 1)

    def test_other_errors(self):
        with self.assertRaises(AuthenticationError):
            VehicleImagery("wrong", base_url=self.url).brands()
        with self.assertRaises(PermissionDeniedError):
            self.vi.models("Porsche")
        with self.assertRaises(APIError) as caught:
            self.vi.request("/api/unknown")
        self.assertEqual((caught.exception.status, caught.exception.body), (400, "not an object"))

    def test_retries(self):
        self.server.failures = [503, 429]
        self.assertEqual(self.vi.me(), {"access": "all"})
        self.assertEqual((len(self.server.seen), self.sleep.call_count), (3, 2))
        self.server.failures = [429, 429, 429]
        with self.assertRaises(RateLimitError):
            self.vi.me()

    def test_no_connection(self):
        vi = VehicleImagery("test-key", base_url="http://127.0.0.1:1", max_retries=1)
        with self.assertRaises(APIConnectionError):
            vi.brands()
        self.assertEqual(self.sleep.call_count, 1)

    def test_key(self):
        with mock.patch.dict("os.environ", {"VI_API_KEY": "test-key"}):
            self.assertEqual(VehicleImagery(base_url=self.url).me(), {"access": "all"})
        with mock.patch.dict("os.environ", clear=True), self.assertRaises(ValueError):
            VehicleImagery()
        self.assertNotIn("test-key", repr(self.vi))


if __name__ == "__main__":
    unittest.main()

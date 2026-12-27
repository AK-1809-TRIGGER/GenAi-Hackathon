"""Local deployment configuration checks and launch smoke test."""
import importlib.util
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.request import urlopen

from deploy.render_ecs_task import render
from deploy.start import port_from_env

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "123456789012.dkr.ecr.ap-south-1.amazonaws.com/demo:reviewed-01"
ROLE = "arn:aws:iam::123456789012:role/demo-execution"

class DeploymentTests(unittest.TestCase):
    def test_port_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(port_from_env(), 8080)
        for value in ("0", "65536", "not-a-port"):
            with patch.dict(os.environ, {"PORT": value}):
                with self.assertRaises(ValueError):
                    port_from_env()
        with patch.dict(os.environ, {"PORT": "8090"}):
            self.assertEqual(port_from_env(), 8090)

    def test_ecs_render_private_image_and_nonroot(self):
        task = render(IMAGE, ROLE, "ap-south-1", "/ecs/demo")
        container = task["containerDefinitions"][0]
        self.assertEqual(task["executionRoleArn"], ROLE)
        self.assertEqual(task["networkMode"], "awsvpc")
        self.assertEqual(task["requiresCompatibilities"], ["FARGATE"])
        self.assertEqual(container["image"], IMAGE)
        self.assertEqual(container["user"], "10001:10001")
        self.assertEqual(container["portMappings"][0]["containerPort"], 8080)
        self.assertEqual(container["healthCheck"]["command"], ["CMD", "python", "deploy/healthcheck.py"])
        with self.assertRaises(ValueError):
            render("public.example.io/demo:latest", ROLE, "ap-south-1", "/ecs/demo")
        with self.assertRaises(ValueError):
            render(IMAGE.rsplit(":", 1)[0] + ":latest", ROLE, "ap-south-1", "/ecs/demo")
        with self.assertRaises(ValueError):
            render(IMAGE, "invalid", "ap-south-1", "/ecs/demo")

    @unittest.skipUnless(importlib.util.find_spec("streamlit"), "Install requirements.txt to run server smoke test")
    def test_actual_launcher_health(self):
        # Use a free random port so the smoke test can coexist with another server.
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = dict(os.environ, PORT=str(port))
        with tempfile.TemporaryFile(mode="w+b") as logfile:
            server = subprocess.Popen([sys.executable, str(ROOT / "deploy" / "start.py")],
                                      cwd=ROOT, env=env, stdout=logfile, stderr=logfile)
            try:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if server.poll() is not None:
                        break
                    result = subprocess.run([sys.executable, str(ROOT / "deploy" / "healthcheck.py")],
                                            cwd=ROOT, env=env, timeout=5, capture_output=True)
                    if result.returncode == 0:
                        with urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response:
                            self.assertEqual(response.status, 200)
                        return
                    time.sleep(.2)
                logfile.seek(0)
                self.fail("Server failed health check: " + logfile.read().decode("utf-8", "replace")[-2000:])
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)

if __name__ == "__main__":
    unittest.main()

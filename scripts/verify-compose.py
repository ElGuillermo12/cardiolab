"""Valida la topologia de producció sense necessitar cap servidor VPS."""

import json
import subprocess
import os

config = json.loads(
    subprocess.check_output(
        [
            "docker",
            "compose",
            "--env-file",
            ".env.example",
            "-f",
            "compose.yaml",
            "-f",
            "compose.prod.yaml",
            "config",
            "--format",
            "json",
        ]
    )
)
assert config["name"] == "cardiolab"
for service in config["services"].values():
    assert not service.get("ports")
assert set(config["services"]["web"]["networks"]) == {"private", "proxy"}
assert set(config["services"]["db"]["networks"]) == {"private"}
assert set(config["services"]["backend"]["networks"]) == {"private", "garmin_egress"}
assert config["networks"]["private"]["internal"]
assert not config["networks"]["garmin_egress"].get("internal", False)
assert config["networks"]["proxy"]["external"]
assert config["volumes"]["database"]["name"] == "cardiolab_database"
assert config["volumes"]["attachments"]["name"] == "cardiolab_attachments"
labels = config["services"]["web"]["labels"]
assert labels["traefik.docker.network"] == "proxy"
assert labels["traefik.http.routers.cardiolab.tls.certresolver"] == "myresolver"
assert labels["traefik.http.services.cardiolab.loadbalancer.server.port"] == "80"
assert config["services"]["backend"]["environment"]["COOKIE_SECURE"] == "true"
print("Configuració de producció correcta: xarxes, TLS, volums i ports verificats.")

"""Local L0 adapter. Start and stop only our own isolated llama.cpp process."""
from dataclasses import dataclass
from hashlib import file_digest
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile
import time

from ..plant import require, version

IDENTITY = "qwen2.5-3b-instruct-q4_k_m"
MODEL_SHA = "626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d"
SERVER_SHA = "33e6c0c82fb801841565481acd9d5e6ff03bcd84671553696ba2ed5006a48c49"
SETTINGS = dict(temperature=0.35, top_p=0.9, top_k=40, repeat_penalty=1.04,
                cache_prompt=False, stream=False)
PROFILE = dict(id=IDENTITY, model_sha256=MODEL_SHA, server_sha256=SERVER_SHA,
               engine="llama.cpp-b7100", context=4096, threads=4, slots=1,
               template="chatml", settings=SETTINGS)


# The only source of grammar text is the installed adapter.
DECODERS = {"plain-v1": "root ::= [^#]*"}


def fingerprint(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


@dataclass(frozen=True)
class Installation:
    key: str
    equipment: str
    sha: str
    long_generation: bool = False
    context: int = 4096

    def profile(self):
        result = dict(PROFILE, context=self.context, id=self.equipment, model_sha256=self.sha, settings=dict(SETTINGS))
        if self.long_generation:
            result["service"] = dict(call_seconds=70, generation=780)
        return result


# Installation policy only. Equipment keys are not order fields.
STATIONS = {
    "legacy": Installation("E4_MODEL", IDENTITY, MODEL_SHA),
    "q4km": Installation("E9_MODEL", "qwen3-4b-instruct-2507-q4_k_m",
                         "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"),
    "q40": Installation("E9_Q40", "qwen3-4b-instruct-2507-q4_0",
                        "e0ba675d86ab277c61701c6793659b2ae801d95e3be791464c321e6fbf613be2"),
    "q40-8k": Installation("E9_Q40", "qwen3-4b-instruct-2507-q4_0-8k",
                            "e0ba675d86ab277c61701c6793659b2ae801d95e3be791464c321e6fbf613be2",
                            context=8192),
    "q40-long": Installation("E9_Q40", "qwen3-4b-instruct-2507-q4_0-long",
                             "e0ba675d86ab277c61701c6793659b2ae801d95e3be791464c321e6fbf613be2",
                             long_generation=True),
}


def approved(record):
    for item in STATIONS.values():
        if version(record) == version(item.profile()):
            return item.profile()
    require(False, "unknown installation")


class Local:
    def __init__(self, station="legacy"):
        require(type(station) is str and station in STATIONS, "unknown equipment")
        self._installation = STATIONS[station]

    @property
    def profile(self):
        return self._installation.profile()

    def __enter__(self):
        start = time.monotonic_ns()
        model = Path(os.environ[self._installation.key]).resolve(strict=True)
        server = Path(os.environ["E4_SERVER"]).resolve(strict=True)
        require(fingerprint(model) == self._installation.sha and fingerprint(server) == SERVER_SHA,
                "equipment revision")
        self.token = secrets.token_hex(32)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        with tempfile.TemporaryDirectory() as tmp:
            secret = Path(tmp)/"key"
            secret.write_text(self.token + "\n")
            self.proc = subprocess.Popen(
                [server, "-m", model, "--offline", "--host", "127.0.0.1", "--port", str(self.port),
                 "--api-key-file", secret, "--no-webui", "-np", "1", "-c", str(self._installation.context),
                 "-t", str(self.profile["threads"]), "-tb", str(self.profile["threads"]), "-ngl", "0", "--threads-http", "1", "--cache-ram", "0",
                 "-a", self._installation.equipment], cwd=tmp, env={"LD_LIBRARY_PATH": str(server.parent)},
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                for _ in range(900 if self.profile["threads"] == 8 else 300):
                    require(self.proc.poll() is None, "local model unavailable")
                    try:
                        if self.http("/health", None, 1).get("status") == "ok":
                            self.startup_ns = time.monotonic_ns()-start
                            return self
                    except OSError:
                        pass
                    time.sleep(.1)
                raise TimeoutError("model startup")
            except BaseException:
                self.__exit__(None, None, None)
                raise

    def __exit__(self, *exc):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()

    def http(self, path, body, timeout):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            conn.request("POST" if body else "GET", path,
                         json.dumps(body, ensure_ascii=False).encode() if body else None,
                         {"Content-Type": "application/json", "Authorization": "Bearer "+self.token})
            response = conn.getresponse()
            if response.status != 200:
                raise OSError("inference unavailable")
            return json.loads(response.read(500000))
        finally:
            conn.close()

    def prompt(self, message):
        text = message["text"]
        require("<|" not in text, "reserved control token")
        prefix = "<|im_start|>system\nYou are a careful programming assistant.<|im_end|>\n"
        prefix += "<|im_start|>user\n" + text + "<|im_end|>\n<|im_start|>assistant\n"
        return prefix + ("```python\n" if message["format"] == "python" else "") + message.get("start", "")

    def count(self, message, timeout):
        return len(self.http("/tokenize", dict(content=self.prompt(message), add_special=True,
                                                parse_special=True), timeout)["tokens"])

    def generate(self, message, limit, seed, timeout):
        prompt = self.prompt(message)
        body = dict(SETTINGS, prompt=prompt, seed=seed, n_predict=limit,
                    stop=["<|im_end|>", "```"])
        if "temperature" in message:
            t = message["temperature"]
            require(type(t) is float and t in (0.35, 0.8, 1.0), "invalid sampling")
            body["temperature"] = t
        if "constraint" in message:
            require(message["format"] == "python" and message["constraint"] in DECODERS,
                    "unsupported decoding contract")
            body["grammar"] = DECODERS[message["constraint"]]
        if message["format"] == "json":
            body["json_schema"] = message["schema"]
        res = self.http("/completion", body, timeout)
        require(not res.get("truncated") and res.get("model") == self._installation.equipment, "model or context")
        return dict(text=res["content"], prompt=version(prompt), input=res["tokens_evaluated"],
                    output=res["tokens_predicted"], limit=res.get("stop_type") == "limit",
                    seed=seed)

"""Spike helpers: launch QEMU and Cloud Hypervisor guests, park and restore
them, and talk to the guest agent (guest/hs-agent) over the virtio console.

Standard library only. Run from a venv (see ../README.md). Every timestamp
is the host's time.monotonic(), so guest clock jumps never affect a result.
"""

import base64
import http.client
import itertools
import json
import os
import shutil
import signal
import socket
import subprocess
import threading
import time
import uuid
from pathlib import Path

SPIKE = Path(os.environ.get("HS_SPIKE_DIR", Path.home() / "hotstage-spike"))
IMAGES = SPIKE / "images"
KERNEL = IMAGES / "kernel"
BIN = SPIKE / "bin"
RUNS = SPIKE / "runs"
CMDLINE = "root=LABEL=cloudimg-rootfs ro console=ttyS0"
CPUS = int(os.environ.get("HS_CPUS", "4"))
MEM_GIB = int(os.environ.get("HS_MEM_GIB", "16"))
QEMU = "qemu-system-x86_64"
CH = str(BIN / "cloud-hypervisor")
HERE = Path(__file__).resolve().parent


def now():
    return time.monotonic()


def wait_for_path(path, timeout):
    end = now() + timeout
    while not Path(path).exists():
        if now() > end:
            raise TimeoutError(f"{path} did not appear")
        time.sleep(0.001)


class Agent:
    """Client for guest/hs-agent over a Unix socket that the VMM listens on."""

    def __init__(self, path, timeout=30):
        self.path = str(path)
        self.lines = []
        self.events = []
        self.replies = {}
        self.cv = threading.Condition()
        self.ids = itertools.count(1)
        self.closed = False
        end = now() + timeout
        while True:
            try:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect(self.path)
                break
            except OSError:
                self.sock.close()
                if now() > end:
                    raise
                time.sleep(0.002)
        self.connected_at = now()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        buf = b""
        while True:
            try:
                data = self.sock.recv(65536)
            except OSError:
                data = b""
            if not data:
                with self.cv:
                    self.closed = True
                    self.cv.notify_all()
                return
            buf += data
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                self._line(raw.decode(errors="replace").strip(), now())

    def _line(self, line, t):
        parts = line.split(" ")
        with self.cv:
            if parts[0] == "R" and len(parts) >= 3:
                out = base64.b64decode(parts[3]).decode(errors="replace") if len(parts) > 3 else ""
                self.replies[parts[1]] = (int(parts[2]), out, t)
            elif parts[0] == "E" and len(parts) >= 3:
                self.events.append(
                    {"t": t, "name": parts[1], "guest": float(parts[2]), "detail": " ".join(parts[3:])}
                )
            elif line:
                self.lines.append(line)
            self.cv.notify_all()

    def call(self, cmd, timeout=120):
        """Run a bash command as root in the guest; return (rc, output)."""
        rid = str(next(self.ids))
        msg = f"Q {rid} {base64.b64encode(cmd.encode()).decode()}\n"
        self.sock.sendall(msg.encode())
        end = now() + timeout
        with self.cv:
            while rid not in self.replies:
                left = end - now()
                if left <= 0 or self.closed:
                    raise TimeoutError(f"no reply to {cmd!r}")
                self.cv.wait(left)
            rc, out, _ = self.replies.pop(rid)
        return rc, out

    def check(self, cmd, timeout=120, secret=False):
        rc, out = self.call(cmd, timeout)
        if rc != 0:
            shown = "<command withheld: it carries a secret>" if secret else cmd
            raise RuntimeError(f"guest command failed ({rc}): {shown}\n{out}")
        return out

    def put(self, path, data, mode="0600"):
        """Write data to a guest file in small pieces: the virtio console's
        tty buffer is 4 KiB and bash reads it a byte at a time, so long lines
        overflow it."""
        b64 = base64.b64encode(data if isinstance(data, bytes) else data.encode()).decode()
        self.check(f"install -m {mode} /dev/null {path}.b64")
        for i in range(0, len(b64), 1000):
            self.check(f"printf %s {b64[i : i + 1000]} >>{path}.b64", secret=True)
        self.check(f"base64 -d {path}.b64 >{path} && chmod {mode} {path} && rm {path}.b64")

    def wait_event(self, name, timeout, since=0.0):
        end = now() + timeout
        with self.cv:
            while True:
                for e in self.events:
                    if e["name"] == name and e["t"] >= since:
                        return e
                left = end - now()
                if left <= 0 or self.closed:
                    return None
                self.cv.wait(left)

    def ping(self, timeout=30):
        """Wait until the agent answers; returns the host time of the reply.
        A message sent before the guest has the console open is dropped, so
        retry with a short timeout instead of waiting on one request."""
        end = now() + timeout
        while True:
            try:
                self.check("true", 0.25)
                return now()
            except TimeoutError:
                if now() > end:
                    raise

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class Qmp:
    def __init__(self, path, timeout=30):
        wait_for_path(path, timeout)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(str(path))
        self.f = self.sock.makefile("rwb")
        self._read()  # greeting
        self.cmd("qmp_capabilities")

    def _read(self):
        while True:
            msg = json.loads(self.f.readline())
            if "event" not in msg:
                return msg

    def cmd(self, execute, **args):
        req = {"execute": execute}
        if args:
            req["arguments"] = args
        self.f.write(json.dumps(req).encode() + b"\n")
        self.f.flush()
        msg = self._read()
        if "error" in msg:
            raise RuntimeError(f"QMP {execute}: {msg['error']}")
        return msg.get("return")

    def wait_migration(self, timeout=300):
        end = now() + timeout
        while now() < end:
            st = self.cmd("query-migrate").get("status")
            if st == "completed":
                return
            if st in ("failed", "cancelled"):
                raise RuntimeError(f"migration {st}")
            time.sleep(0.002)
        raise TimeoutError("migration")


class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=600)
        self.path_ = str(path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(self.path_)


def ch_api(sock, method, endpoint, body=None):
    conn = UnixHTTP(sock)
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    conn.request(method, f"/api/v1/{endpoint}", body=data, headers=headers)
    resp = conn.getresponse()
    text = resp.read().decode()
    conn.close()
    if resp.status >= 300:
        raise RuntimeError(f"CH {endpoint}: {resp.status} {text}")
    return json.loads(text) if text else None


def host_dns():
    for line in Path("/etc/resolv.conf").read_text().splitlines():
        if line.startswith("nameserver") and "." in line:
            return line.split()[1]
    return "1.1.1.1"


def make_seed(path, instance_id, hostname, static_net=False):
    """A NoCloud seed disk (vfat, label CIDATA), built without root.
    static_net: Cloud Hypervisor guests sit behind a TAP with no DHCP server
    (see ch-netns.sh), so they get a fixed address instead."""
    d = Path(path).parent / "seed"
    d.mkdir(parents=True, exist_ok=True)
    (d / "meta-data").write_text(f"instance-id: {instance_id}\nlocal-hostname: {hostname}\n")
    (d / "user-data").write_text("#cloud-config\n{}\n")
    files = [str(d / "meta-data"), str(d / "user-data")]
    if static_net:
        (d / "network-config").write_text(
            'version: 2\nethernets:\n  id0:\n    match: {macaddress: "52:54:00:12:34:56"}\n'
            "    addresses: [192.168.100.2/24]\n"
            "    routes: [{to: default, via: 192.168.100.1}]\n"
            f"    nameservers: {{addresses: [{host_dns()}]}}\n"
        )
        files.append(str(d / "network-config"))
    subprocess.run(
        ["mkfs.vfat", "-n", "CIDATA", "-C", str(path), "1024"], check=True, stdout=subprocess.DEVNULL
    )
    subprocess.run(["mcopy", "-i", str(path), *files, "::/"], check=True)


def reflink(src, dst):
    subprocess.run(["cp", "--reflink=always", str(src), str(dst)], check=True)
    os.chmod(dst, 0o644)


class Vm:
    """One guest: its directory, VMM process and agent."""

    def __init__(self, backend, name, root=None):
        self.backend = backend
        self.name = name
        self.dir = Path(root or RUNS / "vms") / name
        if self.dir.exists():
            shutil.rmtree(self.dir)
        self.dir.mkdir(parents=True)
        self.proc = None
        self.agent = None
        self.qmp = None
        self.t = {}

    # --- launch
    def qemu_cmd(self, disk, seed, mem, incoming=False, vmgenid=None, fmt="raw"):
        c = [
            QEMU,
            "-name",
            self.name,
            "-machine",
            "q35,accel=kvm,memory-backend=ram",
            "-cpu",
            "host",
            "-smp",
            str(CPUS),
            "-m",
            f"{MEM_GIB}G",
            "-object",
            mem,
            "-kernel",
            str(KERNEL / "vmlinuz"),
            "-initrd",
            str(KERNEL / "initrd.img"),
            "-append",
            CMDLINE,
            "-drive",
            f"file={disk},format={fmt},if=virtio,discard=unmap",
            "-drive",
            f"file={seed},format=raw,if=virtio,readonly=on",
            "-netdev",
            "user,id=n0",
            "-device",
            "virtio-net-pci,netdev=n0,mac=52:54:00:12:34:56",
            "-device",
            "virtio-serial-pci",
            "-chardev",
            f"socket,id=hvc,path={self.dir / 'agent.sock'},server=on,wait=off",
            "-device",
            "virtconsole,chardev=hvc",
            "-chardev",
            f"socket,id=qmp,path={self.dir / 'qmp.sock'},server=on,wait=off",
            "-mon",
            "chardev=qmp,mode=control",
            "-serial",
            f"file:{self.dir / 'console.log'}",
            "-display",
            "none",
            "-vga",
            "none",
            "-device",
            f"vmgenid,guid={vmgenid or uuid.uuid4()}",
        ]
        if incoming:
            c += ["-incoming", "defer"]
        return c

    def ch_cmd(self, disk, seed, mem_opts):
        return [
            CH,
            "--api-socket",
            f"path={self.dir / 'api.sock'}",
            "--kernel",
            str(KERNEL / "vmlinux"),
            "--initramfs",
            str(KERNEL / "initrd.img"),
            "--cmdline",
            CMDLINE,
            "--cpus",
            f"boot={CPUS}",
            "--memory",
            mem_opts,
            "--disk",
            f"path={disk},image_type=raw",
            f"path={seed},readonly=on,image_type=raw",
            "--net",
            "tap=hstap0,mac=52:54:00:12:34:56",
            "--console",
            f"socket={self.dir / 'agent.sock'}",
            "--serial",
            f"file={self.dir / 'console.log'}",
        ]

    def boot(self, disk, seed, mem_backend=None, fmt="raw"):
        """Cold boot. mem_backend: None (anonymous) or a path for a shared
        memory file (used when this VM will become a template)."""
        self.t["create"] = now()
        if self.backend == "qemu":
            if mem_backend:
                mem = f"memory-backend-file,id=ram,size={MEM_GIB}G,mem-path={mem_backend},share=on"
            else:
                mem = f"memory-backend-ram,id=ram,size={MEM_GIB}G"
            cmd = self.qemu_cmd(disk, seed, mem, fmt=fmt)
        else:
            cmd = self.ch_cmd(disk, seed, f"size={MEM_GIB}G")
        self._spawn(cmd)
        self.agent = Agent(self.dir / "agent.sock")
        if self.backend == "qemu":
            self.qmp = Qmp(self.dir / "qmp.sock")
        return self

    def _spawn(self, cmd):
        if self.backend == "ch":
            # Own user and network namespace per VM; see ch-netns.sh.
            cmd = ["pasta", "--config-net", "-q", "--", str(HERE / "ch-netns.sh"), *cmd]
        (self.dir / "cmd.json").write_text(json.dumps(cmd))
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=open(self.dir / "vmm.log", "w"),
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    def park(self, dest):
        """Pause and snapshot to dest (a directory); the VMM then exits."""
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        t0 = now()
        if self.backend == "qemu":
            self.qmp.cmd(
                "migrate-set-capabilities", capabilities=[{"capability": "x-ignore-shared", "state": True}]
            )
            self.qmp.cmd("stop")
            self.qmp.cmd("migrate", uri=f"file:{dest / 'state'}")
            self.qmp.wait_migration()
            self.qmp.cmd("quit")
        else:
            ch_api(self.dir / "api.sock", "PUT", "vm.pause")
            ch_api(self.dir / "api.sock", "PUT", "vm.snapshot", {"destination_url": f"file://{dest}"})
            ch_api(self.dir / "api.sock", "PUT", "vmm.shutdown")
        self.proc.wait(timeout=120)
        self.t["park_s"] = now() - t0
        self.stop()
        return self.t["park_s"]

    def restore(self, tpl, disk, mode=None):
        """Restore a clone of template tpl (a dict from template.json)."""
        snap = Path(tpl["snapshot"])
        self.t["create"] = now()
        if self.backend == "qemu":
            mem = (
                f"memory-backend-file,id=ram,size={MEM_GIB}G,mem-path={tpl['mem']},"
                "share=off,readonly=on,rom=off"
            )
            self._spawn(self.qemu_cmd(disk, tpl["seed"], mem, incoming=True))
            self.qmp = Qmp(self.dir / "qmp.sock")
            self.qmp.cmd(
                "migrate-set-capabilities", capabilities=[{"capability": "x-ignore-shared", "state": True}]
            )
            self.qmp.cmd("migrate-incoming", uri=f"file:{snap / 'state'}")
            self.qmp.wait_migration()
            self.t["restored"] = now()
            if self.qmp.cmd("query-status")["status"] != "running":
                self.qmp.cmd("cont")
        else:
            csnap = self.dir / "snapshot"
            csnap.mkdir()
            for f in snap.iterdir():
                if f.name == "config.json":
                    continue
                os.link(f, csnap / f.name)  # same inode: shared host page cache
            cfg = json.loads((snap / "config.json").read_text())
            cfg["disks"][0]["path"] = str(disk)
            cfg["serial"]["file"] = str(self.dir / "console.log")
            (csnap / "config.json").write_text(json.dumps(cfg))
            r = f"source_url=file://{csnap},memory_restore_mode={mode or 'copyonwrite'},resume=true"
            r += f",console_socket={self.dir / 'agent.sock'}"
            self._spawn([CH, "--api-socket", f"path={self.dir / 'api.sock'}", "--restore", r])
        self.agent = Agent(self.dir / "agent.sock")
        return self

    # --- teardown
    def stop(self):
        if self.agent:
            self.agent.close()
        p = self.proc
        if p and p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGTERM)
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait(timeout=10)
            except ProcessLookupError:
                pass

    def remove(self, keep_logs=True):
        self.stop()
        for f in self.dir.iterdir():
            if keep_logs and f.suffix in (".log", ".json"):
                continue
            if f.is_dir():
                shutil.rmtree(f)
            else:
                f.unlink(missing_ok=True)

    def pids(self):
        """The VMM's process group (pasta, ch-netns.sh and the VMM for CH)."""
        if not self.proc or self.proc.poll() is not None:
            return []
        out = subprocess.run(["pgrep", "-g", str(self.proc.pid)], capture_output=True, text=True)
        return [int(x) for x in out.stdout.split()]

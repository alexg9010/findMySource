"""The fms -i animation for the README, from examples/r-project.

    python docs/terminal_demo.py        # -> docs/img/fms-i.gif

Needs fzf and agg (https://github.com/asciinema/agg) on PATH. Types into fms -i in a pseudo-terminal (Linux, macOS),
records it as an asciicast and renders that with agg.
"""
import fcntl, json, os, pty, select, shutil, struct, subprocess, sys, tempfile, termios, time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "examples"))
import set_dates  # noqa: E402

COLS, ROWS = 110, 30
OUT = os.path.join(REPO, "docs", "img", "fms-i.gif")
# (keys to type, seconds to wait after them); "\x15" clears fzf's query, "\r" picks
STEPS = [("pca", 3.5), ("\x15", 0.3), ("02_model", 3.5), ("\x15", 0.3), ("figures/", 3.5), ("\r", 4)]


def main():
    proj = os.path.join(tempfile.mkdtemp(prefix="fms-demo-"), "r-project")
    shutil.copytree(os.path.join(REPO, "examples", "r-project"), proj)
    set_dates.main(proj)  # realistic dates, so one output is possibly stale
    env = {**os.environ, "PYTHONPATH": REPO, "TERM": "xterm-256color", "FZF_DEFAULT_OPTS": "", "COLUMNS": str(COLS)}
    subprocess.run([sys.executable, "-m", "findmysource"], cwd=proj, env=env, check=True, capture_output=True)

    events, t0 = [], time.time()
    emit = lambda s: events.append([round(time.time() - t0, 3), "o", s])
    for ch in "$ fms -i": emit(ch); time.sleep(0.08)
    emit("\r\n")
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(proj); os.execve(sys.executable, [sys.executable, "-m", "findmysource", "-i"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))

    def pump(secs):
        end = time.time() + secs
        while time.time() < end:
            try:
                if select.select([fd], [], [], 0.05)[0]: emit(os.read(fd, 65536).decode(errors="replace"))
            except OSError: return
    pump(2)
    for keys, wait in STEPS:
        for ch in keys: os.write(fd, ch.encode()); pump(0.12)
        pump(wait)
    os.waitpid(pid, 0)

    cast = os.path.join(os.path.dirname(proj), "fms-i.cast")
    with open(cast, "w") as fh:
        fh.write(json.dumps({"version": 2, "width": COLS, "height": ROWS}) + "\n")
        fh.writelines(json.dumps(e) + "\n" for e in events)
    subprocess.run(["agg", "--font-size", "16", "--idle-time-limit", "5", cast, OUT], check=True)
    print(OUT)


if __name__ == "__main__":
    main()

"""Local test page. Start with uv run python test_site.py. Ctrl+C to stop."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Is server se project files serve nahi hoti. Sirf neeche wala HTML milta hai.
HTML = b"""<!doctype html><html lang="en"><title>Omega Test</title>
<style>body{max-width:36rem;margin:12vh auto;font:20px system-ui;background:#121826;color:white}
button{padding:1em 2em;background:#89eddb;border:none;border-radius:10px;font-weight:bold}</style>
<h1>Omega Test</h1><p id="result">Count: 0</p><button type="button">Increment</button>
<script>
let n = 0;
document.querySelector('button').onclick = () => {
  document.querySelector('#result').textContent = 'Count: ' + (++n);
  console.error('OMEGA_TEST_ERROR');
};
</script></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(HTML)))
        self.end_headers()
        self.wfile.write(HTML)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        print("Open http://127.0.0.1:8765/  |  Ctrl+C to stop", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

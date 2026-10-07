import os
from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.parse

DATA_DIR = os.path.join(os.path.dirname(__file__), "s3_storage")
os.makedirs(DATA_DIR, exist_ok=True)

class SimpleS3Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Silent logger
        pass

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("x-amz-request-id", "mock-req-id")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.lstrip("/")
        # If querying bucket root or objects
        local_path = os.path.join(DATA_DIR, path)
        if os.path.isfile(local_path):
            with open(local_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Content-Type", "application/octet-stream")
            self.end_headers()
            self.wfile.write(content)
        else:
            self.send_response(200)
            self.send_header("Content-Type", "application/xml")
            self.end_headers()
            self.wfile.write(b"<ListBucketResult></ListBucketResult>")

    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.lstrip("/")
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        local_path = os.path.join(DATA_DIR, path)
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        with open(local_path, "wb") as f:
            f.write(body)

        self.send_response(200)
        self.send_header("ETag", '"mock-etag"')
        self.end_headers()

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.lstrip("/")
        local_path = os.path.join(DATA_DIR, path)
        if os.path.exists(local_path):
            try:
                os.remove(local_path)
            except OSError:
                pass
        self.send_response(204)
        self.end_headers()

def run(port=9000):
    server = HTTPServer(("127.0.0.1", port), SimpleS3Handler)
    print(f"Mock S3 server running on http://127.0.0.1:{port}")
    server.serve_forever()

if __name__ == "__main__":
    run()

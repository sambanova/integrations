"""A LOCAL stand-in for an OpenAI-compatible /v1/embeddings endpoint. It is NOT SambaCloud.

lightrag-server calls an embedding endpoint over HTTP. SambaCloud serves none, so this serves the same route from a
small local model, which lets you try the server without a SambaStack instance. A SambaStack instance that serves an
embedding model exposes the same OpenAI-style route.

    python local_embeddings_server.py
"""

import base64
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import numpy as np
from dotenv import load_dotenv
from fastembed import TextEmbedding

load_dotenv()

MODEL = os.getenv('EMBEDDING_MODEL', 'BAAI/bge-small-en-v1.5')
PORT = int(os.getenv('EMBEDDINGS_PORT', '8790'))

embedder = TextEmbedding(model_name=MODEL)


def to_base64(row: list[float]) -> str:
    packed: Any = np.array(row, dtype=np.float32)
    return base64.b64encode(packed.tobytes()).decode()


def embed_request(payload: dict[str, Any]) -> dict[str, Any]:
    texts = [payload['input']] if isinstance(payload['input'], str) else payload['input']
    # Typed as Any: numpy 2.x ships type hints that the mypy pinned for this repo cannot read.
    vectors: Any = np.array(list(embedder.embed(texts)), dtype=np.float32)
    rows: list[list[float]] = vectors.tolist()
    # lightrag-server asks for base64 by default; plain floats are the other OpenAI option.
    as_base64 = payload.get('encoding_format') == 'base64'
    data = [
        {
            'object': 'embedding',
            'index': index,
            'embedding': to_base64(row) if as_base64 else row,
        }
        for index, row in enumerate(rows)
    ]
    return {'object': 'list', 'model': MODEL, 'data': data, 'usage': {'prompt_tokens': 0, 'total_tokens': 0}}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if self.path.rstrip('/') != '/v1/embeddings':
            self.send_error(404)
            return
        payload = json.loads(self.rfile.read(int(self.headers.get('content-length', 0))))
        body = json.dumps(embed_request(payload)).encode()
        self.send_response(200)
        self.send_header('content-type', 'application/json')
        self.send_header('content-length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    print(f'Local embeddings stand-in (not SambaCloud): {MODEL} on http://127.0.0.1:{PORT}/v1/embeddings')
    ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()

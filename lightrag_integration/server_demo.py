"""Drive a running lightrag-server over its REST API: insert, wait, then query in every mode.

Start the server first (see README.md), then:

    python server_demo.py
"""

import json
import os
import time
import urllib.request
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

BASE = os.getenv('LIGHTRAG_URL', 'http://127.0.0.1:9621').rstrip('/')
QUESTION = 'Who funds the research vessel, and which team uses it?'
MODES = ('naive', 'local', 'global', 'hybrid', 'mix', 'bypass')
PREVIEW_CHARS = 400


def call(path: str, body: dict[str, Any] | None = None) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, headers={'content-type': 'application/json'})
    with urllib.request.urlopen(request, timeout=300) as response:
        # strict=False: content_summary can hold a raw newline from the inserted text.
        return json.loads(response.read().decode(), strict=False)


def wait_until_processed(track_id: str) -> dict[str, Any]:
    """The insert request returns before anything has run, so poll until the document is processed or failed."""
    for _ in range(120):
        documents = call(f'/documents/track_status/{track_id}')['documents']
        # The list is empty for a moment right after the insert, before the document is registered.
        if documents and documents[0]['status'] in ('processed', 'failed'):
            result: dict[str, Any] = documents[0]
            return result
        time.sleep(3)
    raise SystemExit('Timed out waiting for the document to be processed.')


def main() -> None:
    health = call('/health')
    config = health['configuration']
    print(f"Server: {health['status']}, chat model {config['llm_model']} on {config['llm_binding_host']}")
    print(f"Embeddings: {config['embedding_model']} on {config['embedding_binding_host']} (not SambaCloud)")

    text = Path('data/harbor.txt').read_text()
    inserted = call('/documents/text', {'text': text, 'file_source': 'harbor.txt'})
    print(f"\nInsert: {inserted['status']}, track_id {inserted['track_id']}")
    document = wait_until_processed(inserted['track_id'])
    if document['status'] == 'failed':
        raise SystemExit(f"Processing failed: {document['error_msg']}")
    print(f"Document {document['status']}, {document['chunks_count']} chunk(s), error_msg: {document['error_msg']}")

    print(f'\nQuestion: {QUESTION}')
    for mode in MODES:
        started = time.monotonic()
        answer = call('/query', {'query': QUESTION, 'mode': mode})['response'].strip()
        shown = answer if len(answer) <= PREVIEW_CHARS else answer[:PREVIEW_CHARS].rstrip() + ' ...'
        print(f'\n=== {mode} ({time.monotonic() - started:.0f} s) ===\n{shown}')

    print('\n=== /query/data, local ===')
    data = call('/query/data', {'query': 'Who is Marcus Chen?', 'mode': 'local'})['data']
    counts = {name: len(data[name]) for name in ('entities', 'relationships', 'chunks')}
    print(f"{counts['entities']} entities, {counts['relationships']} relationships, {counts['chunks']} chunk(s)")

    print('\n=== /query/stream, hybrid ===')
    request = urllib.request.Request(
        BASE + '/query/stream',
        data=json.dumps({'query': 'Who leads the Coral Nursery Initiative?', 'mode': 'hybrid'}).encode(),
        headers={'content-type': 'application/json'},
    )
    lines = 0
    with urllib.request.urlopen(request, timeout=300) as response:
        for raw in response:
            piece = json.loads(raw.decode(), strict=False)
            lines += 1
            print(piece.get('response', ''), end='', flush=True)
    print(f'\n[{lines} lines streamed, the first holds the references]')


if __name__ == '__main__':
    main()

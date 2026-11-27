from functools import lru_cache
from itertools import islice
import os
from pathlib import Path
import sqlite3
from time import time_ns
from uuid import uuid4

from flask import Flask, jsonify, request


ROOT = Path(__file__).resolve().parent
CATEGORIES = {'study', 'club', 'life'}
MINUTES = {'5', '10', '15', '30'}
TABLE_NAME = 'HokagoPosts'
PARTITION = 'board'
LIMIT = 30

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 8192


@app.get('/')
def index():
    page = (ROOT / 'index.html').read_text(encoding='utf-8')
    if os.getenv('BOARD_STATIC_ONLY') != '1':
        page = page.replace('data-mode="static"', 'data-mode="flask"', 1)
    return page


@lru_cache(maxsize=1)
def table_client(connection_string):
    from azure.data.tables import TableServiceClient

    service = TableServiceClient.from_connection_string(connection_string)
    return service.create_table_if_not_exists(TABLE_NAME)


def database():
    default_dir = Path('/home/data') if os.getenv('WEBSITE_SITE_NAME') else ROOT / 'instance'
    path = Path(os.getenv('BOARD_DATABASE', str(default_dir / 'hokago.sqlite3')))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            minutes INTEGER NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL
        )
    ''')
    return connection


def public_post(record):
    return {name: record[name] for name in ('category', 'minutes', 'title', 'body')}


def recent_posts(connection_string):
    if connection_string:
        records = table_client(connection_string).query_entities(
            "PartitionKey eq 'board'", results_per_page=LIMIT
        )
        return [public_post(record) for record in islice(records, LIMIT)]

    connection = database()
    try:
        records = connection.execute('SELECT * FROM posts ORDER BY id LIMIT ?', (LIMIT,))
        return [public_post(record) for record in records]
    finally:
        connection.close()


def save_post(post, connection_string):
    # A descending timestamp sorts new posts first in both storage backends.
    post_id = f'{10**20 - time_ns():020d}-{uuid4().hex}'
    if connection_string:
        table_client(connection_string).create_entity(
            {'PartitionKey': PARTITION, 'RowKey': post_id, **post}
        )
        return

    connection = database()
    try:
        with connection:
            connection.execute(
                'INSERT INTO posts (id, category, minutes, title, body) '
                'VALUES (:id, :category, :minutes, :title, :body)',
                {'id': post_id, **post},
            )
    finally:
        connection.close()


def check_post(data):
    if not isinstance(data, dict):
        return None
    for name in ('category', 'minutes', 'title', 'body'):
        if not isinstance(data.get(name), str):
            return None

    category = data['category']
    minutes = data['minutes']
    title = data['title'].strip()
    body = data['body'].strip()
    if category not in CATEGORIES or minutes not in MINUTES:
        return None
    if not 1 <= len(title) <= 40 or not 1 <= len(body) <= 240:
        return None
    return {'category': category, 'minutes': int(minutes), 'title': title, 'body': body}


@app.errorhandler(413)
def payload_too_large(_error):
    return jsonify(error='投稿が長すぎます。'), 413


@app.route('/api/posts', methods=['GET', 'POST'])
def posts():
    if os.getenv('BOARD_STATIC_ONLY') == '1':
        return jsonify(error='投稿の受付は行っていません。'), 404

    post = None
    if request.method == 'POST':
        post = check_post(request.get_json(silent=True))
        if post is None:
            return jsonify(error='カテゴリ、時間、タイトル、相談内容を確認してください。'), 400

    connection_string = os.getenv('AZURE_STORAGE_CONNECTION_STRING')
    try:
        if request.method != 'POST':
            return jsonify(recent_posts(connection_string))

        save_post(post, connection_string)
        return jsonify(post), 201
    except Exception as error:
        app.logger.error('Post storage failed: %s', type(error).__name__)
        return jsonify(error='現在、投稿データを利用できません。少し待ってからお試しください。'), 503

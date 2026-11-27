# 放課後ボード

高校生が空き時間で助けられる相談を探す掲示板。`requirements.md` は提出用の要件定義、`requirements.txt` は Python の依存パッケージ一覧です。

## ローカル

- 静的版：`index.html` をブラウザーで開く。
- Flask 版：プロジェクト直下で実行する。

  ```sh
  python -m pip install -r requirements.txt
  python -m flask --app app run
  ```

  `http://127.0.0.1:5000/` を開く。標準の保存先は `instance/hokago.sqlite3`。

## Azure App Service

1. Web App を作成する。コード、Python 3.12、Linux を選ぶ。使用できる場合は Free F1 を選ぶ。
2. GitHub を使う場合は、このフォルダーの中身をリポジトリのルートに配置し、App Service の Deployment Center でそのリポジトリとブランチを選択する。課題の指示に従ってリポジトリを Public にする。
3. デプロイが完了したら App Service の Default domain を開く。課題を静的版で公開する場合は、App Service の環境変数に `BOARD_STATIC_ONLY=1` を設定する。
4. Azure Table Storage を利用する場合は、App Service の Environment variables の **App settings** に `AZURE_STORAGE_CONNECTION_STRING` を追加する。値は Azure 側だけに入力する。初回アクセス時に `HokagoPosts` テーブルを作成する。設定しない場合、Flask 版は SQLite を使用する。
5. 公開後に、実際の URL を `requirements.md` の最後に記入する。

接続文字列、SAS トークン、発行プロファイルは GitHub に登録しない。

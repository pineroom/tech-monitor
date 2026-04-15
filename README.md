# Tech Monitor 🔍

毎朝11時（JST）に技術イベントをWeb検索で監視し、Slackに通知するGitHub Actionsワークフローです。

## 監視対象イベント

1. ClaudeAIが外部SSDにアクセスできるようになった
2. SiriのファウンデーションモデルがGeminiカスタムモデルになった
3. 日本でCarPlayにGeminiカスタムモデルが使えるようになった
4. Google MapsでGeminiが使えるようになった

## Slack通知の種類

| 通知 | タイミング | 内容 |
|------|-----------|------|
| 🚨 アラート | イベント検知時のみ | 検知した事象と根拠URL |
| 📋 調査レポート | 毎日（必ず送信） | 全4件の調査結果と検索クエリ |

---

## セットアップ手順

### 1. リポジトリを作成

GitHubで新規リポジトリを作成し、このコードをプッシュします。

```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/<あなたのユーザー名>/tech-monitor.git
git push -u origin main
```

### 2. APIキーを取得

#### Anthropic API Key
1. https://console.anthropic.com にアクセス
2. 「API Keys」→「Create Key」
3. キーをコピーして保管

#### Brave Search API Key
1. https://brave.com/search/api/ にアクセス
2. 「Get Started for Free」→アカウント作成
3. 無料プラン（月2,000クエリ）を選択
4. APIキーをコピーして保管

#### Slack Incoming Webhook URL
1. https://api.slack.com/apps にアクセス
2. 「Create New App」→「From scratch」
3. 「Incoming Webhooks」→「Activate Incoming Webhooks」をオン
4. 「Add New Webhook to Workspace」→`#general` を選択
5. Webhook URLをコピーして保管

### 3. GitHub Secretsを設定

GitHubリポジトリの **Settings → Secrets and variables → Actions** で以下を追加：

| Secret名 | 値 |
|----------|-----|
| `ANTHROPIC_API_KEY` | AnthropicのAPIキー |
| `BRAVE_API_KEY` | Brave SearchのAPIキー |
| `SLACK_WEBHOOK_URL` | SlackのWebhook URL |

### 4. 動作確認（手動実行）

GitHubリポジトリの **Actions タブ** → 「Tech Monitor」→「Run workflow」で即時実行できます。

---

## ファイル構成

```
tech-monitor/
├── .github/
│   └── workflows/
│       └── monitor.yml   # GitHub Actionsスケジューラー
├── monitor.py             # メイン監視スクリプト
├── requirements.txt       # Pythonパッケージ
└── README.md
```

## コスト目安

| サービス | 料金 |
|---------|------|
| GitHub Actions | 無料（月2,000分枠内） |
| Brave Search API | 無料（月2,000クエリ枠内） |
| Claude Haiku API | 約$0.001/回 → 月約$0.03 |
| Slack Webhook | 無料 |

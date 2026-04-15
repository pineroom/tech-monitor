#!/usr/bin/env python3
"""
Tech Monitor - 技術イベント監視スクリプト
毎朝11時（JST）に実行され、特定の技術イベントを検知してSlackに通知する
"""

import os
import json
import requests
from datetime import datetime, timezone, timedelta
from anthropic import Anthropic

# ===== 設定 =====
CONDITIONS = [
    {
        "id": 1,
        "description": "ClaudeAIが外部SSDにアクセスできるようになった",
        "queries": [
            "Claude AI external SSD access filesystem",
            "Anthropic Claude file system external drive support"
        ]
    },
    {
        "id": 2,
        "description": "SiriのファウンデーションモデルがGeminiカスタムモデルになった",
        "queries": [
            "Siri Gemini foundation model Apple",
            "Apple Siri Google Gemini AI model integration"
        ]
    },
    {
        "id": 3,
        "description": "日本でCarPlayにGeminiカスタムモデルが使えるようになった",
        "queries": [
            "CarPlay Gemini AI Japan available",
            "Google Gemini CarPlay Japan launch"
        ]
    },
    {
        "id": 4,
        "description": "Google MapsでGeminiが使えるようになった",
        "queries": [
            "Google Maps Gemini AI integration",
            "Google Maps Gemini feature release"
        ]
    }
]

JST = timezone(timedelta(hours=9))


def get_jst_now() -> str:
    return datetime.now(JST).strftime("%Y-%m-%d %H:%M JST")


def brave_search(query: str, api_key: str, count: int = 5) -> list[dict]:
    """Brave Search APIで検索し、結果リストを返す"""
    url = "https://api.search.brave.com/res/v1/web/search"
    headers = {
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "X-Subscription-Token": api_key
    }
    params = {
        "q": query,
        "count": count,
        "freshness": "pd"  # 過去24時間
    }
    try:
        resp = requests.get(url, headers=headers, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        results = []
        for item in data.get("web", {}).get("results", []):
            results.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "description": item.get("description", "")
            })
        return results
    except Exception as e:
        print(f"  Brave Search エラー: {e}")
        return []


def judge_with_claude(condition: dict, search_results: list[dict], client: Anthropic) -> dict:
    """Claude APIで検索結果を判定する"""

    results_text = ""
    for i, r in enumerate(search_results, 1):
        results_text += f"\n[記事{i}]\nタイトル: {r['title']}\nURL: {r['url']}\n概要: {r['description']}\n"

    if not results_text:
        results_text = "（検索結果なし）"

    prompt = f"""以下の検索結果を読んで、条件が達成されたかどうかを判定してください。

【判定条件】
{condition['description']}

【検索結果】
{results_text}

【重要な判定基準】
- 「正式リリース」「一般提供開始」「利用可能になった」という明確な事実のみをTrueとする
- 噂・予測・リーク・ベータテストはFalseとする
- 検索結果が古い情報や無関係な場合はFalseとする

以下のJSON形式のみで回答してください（説明文・マークダウン不要）:
{{"met": false, "reason": "判定理由を1〜2文で", "source_url": "根拠となった記事のURL（なければnull）"}}"""

    try:
        response = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}]
        )
        text = response.content[0].text.strip()
        # JSONフェンスを除去
        text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        print(f"  Claude判定エラー: {e}")
        return {"met": False, "reason": f"判定エラー: {e}", "source_url": None}


def send_slack(webhook_url: str, blocks: list) -> bool:
    """Slackにブロック形式で送信する"""
    try:
        resp = requests.post(
            webhook_url,
            json={"blocks": blocks},
            timeout=10
        )
        return resp.status_code == 200
    except Exception as e:
        print(f"Slack送信エラー: {e}")
        return False


def build_alert_blocks(triggered: list[dict], timestamp: str) -> list:
    """イベント検知時のSlackブロックを構築する"""
    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "🚨 技術イベント検知アラート"}
        },
        {
            "type": "context",
            "elements": [{"type": "mrkdwn", "text": f"検知日時: {timestamp}"}]
        },
        {"type": "divider"}
    ]
    for item in triggered:
        cond = item["condition"]
        judge = item["judgment"]
        source = f"\n>ソース: {judge['source_url']}" if judge.get("source_url") else ""
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"✅ *{cond['description']}*\n>{judge['reason']}{source}"
            }
        })
    blocks.append({"type": "divider"})
    blocks.append({
        "type": "context",
        "elements": [{"type": "mrkdwn", "text": "詳細は調査レポートをご確認ください。"}]
    })
    return blocks


def build_report_blocks(results: list[dict], timestamp: str) -> list:
    """調査レポートのSlackブロックを構築する"""
    triggered_count = sum(1 for r in results if r["judgment"]["met"])

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "📋 毎朝の技術動向調査レポート"}
        },
        {
            "type": "context",
            "elements": [{"type": "mrkdwn", "text": f"調査日時: {timestamp}　|　検知件数: {triggered_count}/{len(results)}"}]
        },
        {"type": "divider"}
    ]

    for item in results:
        cond = item["condition"]
        judge = item["judgment"]
        queries = item["queries_used"]
        status = "✅ *検知*" if judge["met"] else "⬜ 未検知"
        source_text = f"\n>📎 <{judge['source_url']}|ソース記事>" if judge.get("source_url") else ""

        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"{status}　{cond['description']}\n"
                    f">_{judge['reason']}_{source_text}\n"
                    f">検索クエリ: `{'` / `'.join(queries)}`"
                )
            }
        })

    blocks.append({"type": "divider"})
    blocks.append({
        "type": "context",
        "elements": [{"type": "mrkdwn", "text": "🤖 Powered by Claude Haiku + Brave Search via GitHub Actions"}]
    })
    return blocks


def main():
    # 環境変数の読み込み
    anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY")
    brave_api_key = os.environ.get("BRAVE_API_KEY")
    slack_webhook_url = os.environ.get("SLACK_WEBHOOK_URL")

    missing = []
    if not anthropic_api_key:
        missing.append("ANTHROPIC_API_KEY")
    if not brave_api_key:
        missing.append("BRAVE_API_KEY")
    if not slack_webhook_url:
        missing.append("SLACK_WEBHOOK_URL")
    if missing:
        raise EnvironmentError(f"環境変数が未設定です: {', '.join(missing)}")

    client = Anthropic(api_key=anthropic_api_key)
    timestamp = get_jst_now()

    print(f"=== Tech Monitor 開始: {timestamp} ===\n")

    all_results = []

    for condition in CONDITIONS:
        print(f"[{condition['id']}] {condition['description']}")

        # 全クエリの検索結果を統合
        all_search_results = []
        for query in condition["queries"]:
            print(f"  検索中: {query}")
            results = brave_search(query, brave_api_key)
            all_search_results.extend(results)

        # 重複URLを除去
        seen_urls = set()
        unique_results = []
        for r in all_search_results:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                unique_results.append(r)

        print(f"  取得記事数: {len(unique_results)}件")

        # Claude判定
        judgment = judge_with_claude(condition, unique_results, client)
        print(f"  判定: {'✅ 検知' if judgment['met'] else '⬜ 未検知'} - {judgment['reason']}")

        all_results.append({
            "condition": condition,
            "judgment": judgment,
            "queries_used": condition["queries"]
        })

    # 検知した条件を抽出
    triggered = [r for r in all_results if r["judgment"]["met"]]

    # --- Slack送信 ---
    # 1. イベント検知時はアラートを先に送信
    if triggered:
        print(f"\n🚨 {len(triggered)}件のイベントを検知 - アラート送信中...")
        alert_blocks = build_alert_blocks(triggered, timestamp)
        send_slack(slack_webhook_url, alert_blocks)

    # 2. 調査レポートは常に送信
    print("\n📋 調査レポート送信中...")
    report_blocks = build_report_blocks(all_results, timestamp)
    send_slack(slack_webhook_url, report_blocks)

    print("\n=== 完了 ===")


if __name__ == "__main__":
    main()

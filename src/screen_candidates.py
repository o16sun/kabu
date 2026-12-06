from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo
import json
import feedparser
import pandas as pd
import yfinance as yf


ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_JSON = ROOT_DIR / "docs" / "candidates.json"

# 東証の監視ユニバース（40件以上表示できるよう拡充）
WATCHLIST = [
    ("7806", "MTG"),
    ("9984", "ソフトバンクグループ"),
    ("8136", "サンリオ"),
    ("7201", "日産自動車"),
    ("8267", "イオン"),
    ("9434", "ソフトバンク"),
    ("5401", "日本製鉄"),
    ("2267", "ヤクルト本社"),
    ("2437", "Shinwa Wise Holdings"),
    ("2281", "プリマハム"),
    ("7211", "三菱自動車工業"),
    ("7832", "バンダイナムコホールディングス"),
    ("3197", "すかいらーくホールディングス"),
    ("4680", "ラウンドワン"),
    ("9042", "阪急阪神ホールディングス"),
    ("9503", "関西電力"),
    ("8001", "伊藤忠商事"),
    ("6479", "ミネベアミツミ"),
    ("7538", "大水"),
    ("6178", "日本郵政"),
    ("4519", "中外製薬"),
    ("4502", "武田薬品工業"),
    ("4503", "アステラス製薬"),
    ("4568", "第一三共"),
    ("7261", "マツダ"),
    ("5892", "yutori"),
    ("6098", "リクルートホールディングス"),
    ("7202", "いすゞ自動車"),
    ("7867", "タカラトミー"),
    ("7564", "ワークマン"),
    ("2782", "セリア"),
    ("7203", "トヨタ自動車"),
    ("6758", "ソニーグループ"),
    ("8306", "三菱UFJフィナンシャル・グループ"),
    ("6857", "アドバンテスト"),
    ("8035", "東京エレクトロン"),
    ("6501", "日立製作所"),
    ("7011", "三菱重工業"),
    ("8316", "三井住友フィナンシャルグループ"),
    ("8411", "みずほフィナンシャルグループ"),
    ("9432", "日本電信電話"),
    ("9433", "KDDI"),
    ("7974", "任天堂"),
    ("8058", "三菱商事"),
]

POSITIVE_WORDS = [
    "上方修正", "増益", "最高益", "好決算", "自社株買い", "増配",
    "提携", "受注", "新製品", "買い", "上昇", "反発", "突破", "好調"
]
NEGATIVE_WORDS = [
    "下方修正", "減益", "赤字", "悪決算", "公募増資", "減配",
    "リコール", "不祥事", "訴訟", "売り", "下落", "急落", "懸念", "下方"
]


def fetch_news_summary(code: str, name: str) -> tuple[int, str, str]:
    """
    GoogleニュースRSSから直近の見出しを取得し、ニューススコア・要約・最新見出しを返す。
    """
    query = quote(f"{code} {name} 株")
    url = f"https://news.google.com/rss/search?q={query}&hl=ja&gl=JP&ceid=JP:ja"
    try:
        feed = feedparser.parse(url)
        entries = getattr(feed, "entries", [])[:5]
        if not entries:
            return 0, "直近ニュース特記事項なし", ""

        score = 0
        matched_headlines = []
        for entry in entries:
            title = str(entry.get("title", "")).strip()
            if not title:
                continue
            matched_headlines.append(title)
            for w in POSITIVE_WORDS:
                if w in title:
                    score += 1
            for w in NEGATIVE_WORDS:
                if w in title:
                    score -= 1

        score = max(-3, min(3, score))
        latest_title = matched_headlines[0] if matched_headlines else ""
        if score >= 2:
            news_note = "好材料ニュース優勢"
        elif score == 1:
            news_note = "ややポジティブ材料あり"
        elif score <= -2:
            news_note = "悪材料ニュースに注意"
        elif score == -1:
            news_note = "ややネガティブ材料あり"
        else:
            news_note = "ニュース中立（値動き中心）"

        return score, news_note, latest_title
    except Exception:
        return 0, "ニュース取得スキップ", ""


def build_forecast(change_pct: float, short_return_pct: float, news_score: int) -> tuple[str, str]:
    """
    1〜2日（数時間でも可）の現物短期トレード想定の機械的予想ラベルと解説を返す。
    """
    composite = (change_pct * 0.6) + (short_return_pct * 0.4) + (news_score * 0.8)

    if composite >= 2.5:
        label = "続伸期待（強気）"
        horizon = "数時間〜1日"
    elif composite >= 0.5:
        label = "短期反発・上昇優位"
        horizon = "1〜2日"
    elif composite <= -2.0:
        label = "押し目待ち・反落警戒"
        horizon = "1〜2日"
    else:
        label = "レンジ・出来高様子見"
        horizon = "1〜2日"

    return horizon, label


def fetch_market_dataframe() -> pd.DataFrame:
    """
    yfinance から東証銘柄の直近株価・出来高を取得し、時事ニュースと短期予想を付与する。
    """
    tickers = [f"{code}.T" for code, _ in WATCHLIST]
    rows = []

    data = yf.download(
        tickers=tickers,
        period="5d",
        interval="1d",
        group_by="ticker",
        auto_adjust=True,
        threads=True,
        progress=False,
    )

    for code, name in WATCHLIST:
        ticker = f"{code}.T"
        try:
            if isinstance(data.columns, pd.MultiIndex):
                if ticker not in data.columns.get_level_values(0):
                    continue
                df_t = data[ticker].dropna(how="all")
            else:
                df_t = data.dropna(how="all")

            if df_t.empty or "Close" not in df_t.columns or "Volume" not in df_t.columns:
                continue

            closes = df_t["Close"].dropna()
            volumes = df_t["Volume"].dropna()
            if len(closes) < 2 or volumes.empty:
                continue

            latest_price = float(closes.iloc[-1])
            prev_price = float(closes.iloc[-2])
            change_pct = ((latest_price - prev_price) / prev_price * 100.0) if prev_price else 0.0

            first_price = float(closes.iloc[0])
            short_return_pct = ((latest_price - first_price) / first_price * 100.0) if first_price else 0.0

            latest_volume = int(volumes.iloc[-1])
            if latest_volume <= 0:
                continue

            news_score, news_note, latest_headline = fetch_news_summary(code, name)
            horizon, forecast_label = build_forecast(change_pct, short_return_pct, news_score)
            memo = f"{forecast_label} / {news_note}"
            if latest_headline:
                memo += f"（{latest_headline[:36]}）"

            rows.append(
                {
                    "code": code,
                    "name": name,
                    "side": "現物",
                    "price": round(latest_price, 1),
                    "change_pct": round(change_pct, 2),
                    "volume": latest_volume,
                    "horizon": horizon,
                    "forecast": forecast_label,
                    "signal": memo,
                }
            )
        except Exception as e:
            print(f"[{code} {name}] 取得エラー: {e}")
            continue

    return pd.DataFrame(rows)


def screen_candidates(df: pd.DataFrame, limit: int = 40) -> list[dict]:
    if df.empty:
        return []

    filtered = df[df["side"] == "現物"].copy()
    if "volume" in filtered.columns:
        filtered = filtered.sort_values(by="volume", ascending=False)

    return filtered.head(limit).to_dict(orient="records")


def save_candidates_json(candidates: list[dict], output_path: Path = OUTPUT_JSON) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    now_jst = datetime.now(ZoneInfo("Asia/Tokyo")).strftime("%Y-%m-%d %H:%M:%S JST")

    payload = {
        "updated_at": now_jst,
        "count": len(candidates),
        "candidates": candidates,
    }
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main() -> None:
    df = fetch_market_dataframe()
    candidates = screen_candidates(df, limit=40)
    save_candidates_json(candidates, OUTPUT_JSON)

    print(f"更新完了: {len(candidates)} 件 -> {OUTPUT_JSON}")
    for idx, row in enumerate(candidates, start=1):
        print(
            f"{idx}. [{row.get('code')}] {row.get('name')} | "
            f"価格: {row.get('price')} | 前日比: {row.get('change_pct')}% | "
            f"出来高: {row.get('volume')} | 想定: {row.get('horizon')} | {row.get('signal')}"
        )


if __name__ == "__main__":
    main()

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_JSON = ROOT_DIR / "docs" / "candidates.json"


def fetch_market_dataframe() -> pd.DataFrame:
    """
    東証の市場データを取得する関数。
    TODO: 実データ取得ロジックに差し替え予定。
    """
    sample_rows = [
        {
            "code": "7203",
            "name": "トヨタ自動車",
            "side": "現物",
            "price": 2850.0,
            "volume": 18500000,
            "change_pct": 2.4,
            "horizon": "1〜2日",
            "signal": "出来高増・短期反発狙い",
        },
        {
            "code": "6758",
            "name": "ソニーグループ",
            "side": "現物",
            "price": 3120.0,
            "volume": 9400000,
            "change_pct": 1.8,
            "horizon": "1〜2日",
            "signal": "出来高増・トレンド継続",
        },
        {
            "code": "8306",
            "name": "三菱UFJフィナンシャル・グループ",
            "side": "現物",
            "price": 1745.0,
            "volume": 24100000,
            "change_pct": 1.5,
            "horizon": "数時間〜1日",
            "signal": "出来高上位・押し目圏",
        },
    ]
    return pd.DataFrame(sample_rows)


def screen_candidates(df: pd.DataFrame, limit: int = 20) -> list[dict]:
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
    candidates = screen_candidates(df, limit=20)
    save_candidates_json(candidates, OUTPUT_JSON)

    print(f"更新完了: {len(candidates)} 件 -> {OUTPUT_JSON}")
    for idx, row in enumerate(candidates, start=1):
        print(
            f"{idx}. [{row.get('code')}] {row.get('name')} | "
            f"価格: {row.get('price')} | 出来高: {row.get('volume')} | "
            f"期間: {row.get('horizon')} | {row.get('signal')}"
        )


if __name__ == "__main__":
    main()

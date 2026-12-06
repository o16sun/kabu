from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

from config import CONFIG, SCHEDULE_SLOTS_JST
from src.notifier import notify_candidates

def get_slot_label(now_jst: datetime) -> str:
    closest_hour = min(SCHEDULE_SLOTS_JST.keys(), key=lambda h: abs(now_jst.hour - h))
    return SCHEDULE_SLOTS_JST[closest_hour]


def fetch_market_dataframe() -> pd.DataFrame:
    """
    東証銘柄の集計用DataFrameを返す関数。
    必要な列: code, name, close, prev_close, volume, avg_vol_20d
    ※ 30日の作業時に実データ取得（J-Quants / 株価CSV 等）へ差し替え・拡張します。
    """
    return pd.DataFrame(
        columns=["code", "name", "close", "prev_close", "volume", "avg_vol_20d"]
    )


def score_candidates(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    work = df.copy()
    work["vol_ratio"] = work["volume"] / work["avg_vol_20d"].replace(0, np.nan)
    work["price_chg_pct"] = ((work["close"] - work["prev_close"]) / work["prev_close"].replace(0, np.nan)) * 100.0

    filtered = work[
        (work["avg_vol_20d"] >= CONFIG.min_avg_volume_20d)
        & (work["close"] >= CONFIG.min_close_price)
        & (work["vol_ratio"] >= CONFIG.min_volume_ratio)
        & (work["price_chg_pct"] > 0)
    ].copy()

    if filtered.empty:
        return filtered

    vol_score = np.log1p(filtered["vol_ratio"].clip(lower=0))
    mom_score = filtered["price_chg_pct"].clip(lower=0, upper=30) / 10.0
    filtered["score"] = (
        CONFIG.volume_weight * vol_score + CONFIG.momentum_weight * mom_score
    )

    return filtered.sort_values("score", ascending=False).head(CONFIG.top_n)


def format_notification(top_df: pd.DataFrame, now_jst: datetime) -> tuple[str, str]:
    slot = get_slot_label(now_jst)
    title = f"【株候補 TOP{CONFIG.top_n}】{now_jst.strftime('%Y-%m-%d %H:%M')} {slot}"

    if top_df.empty:
        body = "条件に合致する候補データがありませんでした（データソースまたはしきい値を確認してください）。"
        return title, body

    lines = []
    for idx, row in enumerate(top_df.itertuples(index=False), start=1):
        lines.append(
            f"{idx}. {row.code} {row.name} | 終値:{row.close:.1f} ({row.price_chg_pct:+.1f}%) | 出来高比:{row.vol_ratio:.2f}倍"
        )
    return title, "\n".join(lines)


def main() -> None:
    now_jst = datetime.now(ZoneInfo("Asia/Tokyo"))
    raw_df = fetch_market_dataframe()
    top_df = score_candidates(raw_df)
    title, body = format_notification(top_df, now_jst)
    channel = notify_candidates(title, body)
    print(f"通知完了: channel={channel}, candidates={len(top_df)}")


if __name__ == "__main__":
    main()

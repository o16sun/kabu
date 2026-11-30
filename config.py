from dataclasses import dataclass


@dataclass(frozen=True)
class ScreeningConfig:
    top_n: int = 20                      # 抽出する候補数
    min_avg_volume_20d: float = 100_000  # 20日平均出来高の下限（極端な薄商い除外）
    min_close_price: float = 100.0       # 株価下限（極端な低位株除外）
    min_volume_ratio: float = 1.5        # 出来高倍率の下限（直近平均比）
    volume_weight: float = 0.65          # 出来高プラス重視の重み
    momentum_weight: float = 0.35        # 短期値動き（1〜2日/数時間狙い）の重み
    allow_short_selling: bool = False    # 現物中心・空売りなし


CONFIG = ScreeningConfig()

SCHEDULE_SLOTS_JST = {
    4: "朝便 (04:00 JST)",
    12: "昼便 (12:00 JST)",
    18: "夕便 (18:00 JST)",
}

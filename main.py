"""Rank undervisited Roblox games by their chance of a near-term breakout.

The program reads one JSON snapshot per case and emits at most ten game ids.
Only games below 25,000 visits can be emitted, and only when the projected
30-day visit gain is strong enough to clear the fixed score threshold.
"""

import json
import math
import os
import statistics
import sys


ELIGIBLE_VISITS_LIMIT = 25000
BREAKOUT_VISITS = 100000
MAX_PICKS = 10
SCORE_THRESHOLD = 1.1


def clip(value, low, high):
    return max(low, min(high, value))


def as_number(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def clean_daily(value):
    if not isinstance(value, list):
        return []
    return [as_number(item, 0.0) for item in value]


def game_id(game):
    raw = game.get("id")
    if raw is None:
        return None
    text = str(raw)
    return text if text else None


def compute_drift(games):
    """Estimate platform-wide week-over-week drift from established games."""
    ratios = []
    for game in games:
        if not isinstance(game, dict):
            continue
        daily = clean_daily(game.get("daily_visits"))
        visits = as_number(game.get("visits"), 0.0)
        if len(daily) < 14 or visits < ELIGIBLE_VISITS_LIMIT:
            continue
        first_week = sum(daily[:7])
        if first_week > 200:
            ratios.append(sum(daily[7:]) / first_week)
    return statistics.median(ratios) if ratios else 1.0


def score_game(game, daily_drift):
    visits = as_number(game.get("visits"), 0.0)
    if visits >= ELIGIBLE_VISITS_LIMIT:
        return None

    daily = clean_daily(game.get("daily_visits"))
    active = [(index, value) for index, value in enumerate(daily) if value > 0]
    if not active:
        return 0.0

    active_median = statistics.median(value for _, value in active)
    spike_cap = max(60.0, 3.5 * active_median)
    points = [
        (index, math.log(value + 1.0))
        for index, value in active
        if value <= spike_cap
    ]

    if len(points) >= 2:
        xs = [point[0] for point in points]
        ys = [point[1] for point in points]
        x_mean = sum(xs) / len(xs)
        y_mean = sum(ys) / len(ys)
        sxx = sum((x - x_mean) ** 2 for x in xs)
        sxy = sum((x - x_mean) * (y - y_mean) for x, y in points)
        syy = sum((y - y_mean) ** 2 for y in ys)
        if sxx > 0:
            slope = sxy / sxx
            intercept = y_mean - slope * x_mean
            r_squared = (sxy * sxy) / (sxx * syy) if syy > 0 else 0.0
        else:
            slope = 0.0
            intercept = y_mean
            r_squared = 0.0
        try:
            level = math.exp(intercept + slope * len(daily)) - 1.0
        except OverflowError:
            level = float("inf")
    else:
        slope = 0.0
        r_squared = 0.0
        level = active[-1][1]

    slope *= min(1.0, len(points) / 10.0)
    slope = clip(slope, -0.03, 0.25)

    recent_median = statistics.median(daily[-3:]) if daily else 0.0
    level = clip(level, 0.0, 1.35 * recent_median + 30.0)

    favorites = as_number(game.get("favorites"), 0.0)
    avg_session_min = as_number(game.get("avg_session_min"), 0.0)
    favorite_ratio = favorites / max(1.0, visits)
    quality = clip(
        math.sqrt(max(0.0, favorite_ratio / 0.06))
        * math.sqrt(max(0.0, avg_session_min / 15.0)),
        0.35,
        1.7,
    )
    tau = 6.0 + 26.0 * quality

    current = level
    projected = 0.0
    for day in range(1, 31):
        current *= math.exp(slope * math.exp(-day / tau)) * daily_drift
        projected += current

    needed = max(1.0, BREAKOUT_VISITS - visits)
    score = (projected / needed) * (0.55 + 0.45 * max(0.0, r_squared))

    jumps = [
        daily[index] / daily[index - 1]
        for index in range(1, len(daily))
        if daily[index - 1] > 20
    ]
    max_jump = max(jumps) if jumps else 1.0
    if max_jump > 3:
        score *= 0.5
    if len(points) <= 4:
        score *= 0.8
    return score


def rank_games(data):
    if isinstance(data, dict):
        games = data.get("games", [])
    elif isinstance(data, list):
        games = data
    else:
        games = []
    if not isinstance(games, list):
        games = []

    drift = compute_drift(games)
    daily_drift = clip((drift if drift > 0 else 0.0) ** (1.0 / 7.0), 0.97, 1.035)

    scores = {}
    for game in games:
        if not isinstance(game, dict):
            continue
        gid = game_id(game)
        if gid is None:
            continue
        score = score_game(game, daily_drift)
        if score is None:
            continue
        if gid not in scores or score > scores[gid]:
            scores[gid] = score

    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return [gid for gid, score in ordered[:MAX_PICKS] if score >= SCORE_THRESHOLD]


def solve_text(text):
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return {"ranked": []}
    return {"ranked": rank_games(data)}


def render(answer):
    return json.dumps(answer, separators=(",", ":"), ensure_ascii=False)


def solve_file(input_path, output_path):
    with open(input_path, "r", encoding="utf-8") as handle:
        answer = solve_text(handle.read())
    parent = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(parent, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write(render(answer))


def main(argv):
    input_dir = "/input"
    output_dir = "/output"
    if os.path.isdir(input_dir):
        names = sorted(
            name
            for name in os.listdir(input_dir)
            if name.endswith(".in") and os.path.isfile(os.path.join(input_dir, name))
        )
        if names:
            os.makedirs(output_dir, exist_ok=True)
            for name in names:
                solve_file(
                    os.path.join(input_dir, name),
                    os.path.join(output_dir, name[:-3] + ".out"),
                )
            return 0

    if len(argv) == 3:
        solve_file(argv[1], argv[2])
        return 0

    sys.stdout.write(render(solve_text(sys.stdin.read())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

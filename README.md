# Undervisited Radar

This program ranks Roblox games that are still under 25,000 visits by how likely they are to pass 100,000 visits within the next 30 days.

## Input and output

Each case is a JSON snapshot with a `games` array. A game record may include `id`, `name`, `creator`, `visits`, `favorites`, `avg_session_min`, `days_since_release`, and `daily_visits`. Missing fields are tolerated.

The answer is a JSON object with one key:

```json
{"ranked":["g123"]}
```

The list contains at most ten game ids, ordered from most likely to least likely to break out. Games at or above 25,000 visits are never emitted.

## Method

The ranker first estimates platform drift from established games with at least fourteen days of history. For each eligible game, it removes isolated spike days, fits a log-linear trend to the remaining active days, shrinks short or noisy histories, and projects thirty days of visits with a decaying growth rate. Favorite rate and average session length adjust how long the growth tail lasts. A game is emitted only when its projected gain clears the visits still needed to reach 100,000 by the required margin.

## Running

With no arguments, the program reads one snapshot from standard input and writes the answer to standard output. With two arguments, it reads the first path and writes the second path. In the grader layout, it processes every `/input/*.in` file into the matching `/output/*.out` file. Output is deterministic: repeated runs on the same snapshot produce the same bytes.

# Writing the script

## Defaults for a full Short

For a user-specified duration, time the actual read. For a short proof, use a hook and the key reveal, then run `check_script.py --demo`. The [two-shot example](../assets/floating_house.md) fits this format. An X post can use the user's own copy and title preferences.

- **75–110 words of narration** (about 30–40 s at 165 wpm). Short enough to loop, long enough for one real explanation.
- **The hook is one short sentence (14 words or fewer) that states the surprise.** Viewers decide in about a second whether to swipe away.
  - Good: "Your fingers don't wrinkle because they soak up water."
  - Bad: "Have you ever wondered what happens to your fingers in the bath?"
- **One fact per shot (22 words or fewer per VO line).** Every line must be something the animator can *show*. If you can't picture it, rewrite it.
- **Each line opens the next question.** "...and tighten the blood vessels." makes the viewer wonder what that does, and the next shot answers.
- **The answer is the last line, then stop.** No "subscribe", no "part 2", no outro. The loop only works if the ending is abrupt.
- **Plain words, spoken rhythm.** Contractions, short sentences, no jargon without a picture. Read it aloud.
- **Hedge disputed science.** Use "Some scientists think..." rather than inventing certainty.

## Title and emoji
- **3–8 words, Title Case, under 60 characters.** Start with How / Why / Could / What, or use a mini headline ("He Fell With A Collapsing Skyscraper").
- **Exactly one emoji, at the end.** It sets the mood:
  - 🤔 explainers
  - 😮 or 😯 surprising facts
  - 😲 or 🤯 mind-blowing facts
  - 😨 or 😱 danger
  - 😢 or 🥺 sad or heartwarming
  - 🤨 odd
- **Fiction gets a label after the emoji:** "The Reflection 😨 (fiction)".
- **The title asks the question; the video answers it.** Don't put the answer in the title.
- **Description:** keep it short or empty. The title does the work. Add sources in the description if you like.

## Shot tags
`[SHOT n | beat | camera | sfx: a, b]`
- **Beats:** `hook` (shot 1), `setup`, `mechanism`, `proof`, `twist`, `payoff` (last shot).
- **Camera:**
  - `push_in`: emphasis, a reveal of detail
  - `pull_out`: reveal the context, endings
  - `orbit`: show a 3D object
  - `pan_left` / `pan_right`: follow a process
  - `crane_up` / `crane_down`: scale, falling or rising
  - `zoom_impact`: a hit or sudden fact
  - `shake`: impacts or explosions
  - `static`: a held moment
- **Sound effects:** short lowercase names (`whoosh`, `impact`, `squelch`, `crack`, `water_drip`, `heartbeat`). Append `@0.35` to delay an effect by 350 ms from the cut. The mixer looks for the base name in the effects directory.

## Writing process
1. Write the payoff line first. If you can't, the idea isn't ready.
2. Write the hook as the most surprising true sentence about the topic.
3. Fill the mechanism: list the 3–5 steps between hook and payoff, one per shot.
4. Add the visual for every line. Delete any line you can't picture.
5. Run `python scripts/check_script.py`, fix, then read it aloud against a timer.

## Worked example
See [the example](../assets/example_short.md) ("Why Your Fingers Wrinkle In Water 🤔", 90 words, 8 shots). It passes the checker.

## Ideas list format
When asked for ideas, give each as:
`Title with emoji | TOPIC_TYPE | hook frame (what frame one shows) | payoff in one line`

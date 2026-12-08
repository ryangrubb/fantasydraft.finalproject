# Ball Knowledge

A fantasy-football draft quiz game built with [Twine](https://twinery.org/) / [SugarCube 2](https://www.motoslave.net/sugarcube/2/). Pick a past season, draft against computer teams using only preseason ADP, then see how your picks scored. The published game is a single HTML file that needs no server or network.

## Layout

| Path | What it is |
|------|------------|
| `src/story/` | Twee passages and `style.css` (SugarCube story). |
| `src/engine/` | Game logic in plain JavaScript (tested with `node --test`). |
| `src/ui/` | UI passages and scripts. |
| `src/data/` | Generated season data. |
| `tools/` | `setup.sh`, `build.sh`, `test.sh`. `tools/vendor/` is downloaded, not committed. |
| `tests/` | Engine, pipeline and end-to-end tests. |
| `published/ball-knowledge.html` | The playable game. Open it in a browser. |
| `docs/superpowers/` | Design spec and implementation plan. |

## Commands

- `tools/setup.sh` downloads Tweego 2.1.1 and SugarCube 2.37.3 into `tools/vendor/` (safe to re-run).
- `tools/build.sh` compiles the game to `published/ball-knowledge.html` (override with `BK_OUT`).
- `tools/test.sh` runs the engine tests, the pipeline tests and the browser smoke test. The e2e test needs Playwright with Chromium installed globally.

# roastime-control

Scripts that let a program drive a roast in Aillio's RoasTime desktop app: read the live
curve, set power, fan and drum, mark yellowing and first crack, and follow a profile by
bean temperature. Unofficial; not made or endorsed by Aillio.

Written with Claude Code during one roast on a Bullet R1 (firmware 605, RoasTime 4.13.6,
macOS). It has not been tried on any other roaster, firmware or RoasTime version.

**A roaster is a fire risk. Never leave it unattended. The controller can end a roast (heat
off, cooling on) but cannot let the beans out: a person stays at the roaster the whole time.**

## How it works

RoasTime is an Electron app. Started with a debugging port, its page can be scripted over
the Chrome DevTools Protocol, so the scripts call the app's own roaster store. Every change
goes through the same code as the on-screen buttons, shows on screen, and is saved with
the roast.

```sh
# quit RoasTime first, then:
open -a RoasTime --args --remote-debugging-port=9222 --remote-allow-origins='*'
pip install websockets
```

Without restarting RoasTime: `kill -USR1 <pid of RoasTime>` opens the main process's
inspector on port 9229, and `page.py` runs an expression in the window through it. Used
for the library (recipes, roasts, beans) when no roast is running.

## Files

- `page.py`: the same as `cdp.py`, through the inspector above. `python3 page.py '<expression>'`

- `cdp.py`: evaluates JavaScript in the RoasTime page. `python3 cdp.py '<expression>'`
- `r.py`: one roaster action per call.
  - `r.py state`: status, time, IBTS and probe temperature, rate of rise, current settings
  - `r.py preheat 270`: preheat target in °C
  - `r.py prs`: the roaster's PRS button (starts preheat, starts the roast, starts cooling)
  - `r.py power 8`, `r.py fan 3`, `r.py drum 9`
  - `r.py yellow`, `r.py fc`: mark yellowing and first crack on the roast
- `ctl.py <profile>`: the controller. Polls every 2 seconds, logs every 15, applies each step of the
  profile when the IBTS reaches its temperature, confirms each setting from the roaster's
  own report, adds power if the batch is behind pace, and exits with a `NOTIFY` line at
  moments the operator should hear about (ready to charge, roast started, first crack
  near, close to the drop temperature, roast ended). Run it again to continue; progress is kept in
  `ctl_state.json` (delete it before a new roast).

## Profiles

A roast is a file in `profiles/`. `python3 ctl.py --check` reads them all.

```sh
rm -f ctl_state.json
python3 r.py preheat 265        # the profile's "preheat"
python3 ctl.py first-light      # run again with no name to continue after each NOTIFY
```

| Profile | Coffee | Aim | Green | Preheat | Ends at | Roasted here |
|---|---|---|---|---|---|---|
| `after-dark` | Polar Expresso Holiday Blend | Full City | 800 g | 270°C | first crack + 17°C (213 to 219) | 26 Dec 2026 |
| `first-light` | Ethiopia Uraga Raro Boda | City to City+ | 756 g | 265°C | first crack + 9°C (202 to 207) | not yet |
| `front-porch` | Guatemala Xinabajul Donaldo Villatoro | City+ to Full City | 756 g | 270°C | first crack + 15°C (209 to 213) | not yet |
| `lights-out` | Colombia Loma Verde EA Decaf | City+ to Full City | 756 g | 260°C | first crack + 12°C (207 to 211) | not yet |

Temperatures are the IBTS. Each step is applied when the IBTS reaches its temperature;
the step marked `at_first_crack` is also applied the moment first crack is marked. The
roast ends at the marked first crack plus `after_first_crack`, held between `min` and
`max`; with no mark by `no_mark_by` it ends at `if_no_mark`. At the end the controller
presses PRS, which stops the heat and starts cooling. A person still opens the door to
let the beans out.

`after-dark`, first run, 26 Dec 2026: yellowing 4:25, first crack 8:20 at IBTS 195°C,
ended 10:57 at IBTS 214°C (2:37 of development, 24% of the roast).

Why each of the other three is set the way it is, and what was read to decide it, is in
[`PROFILES.md`](PROFILES.md). **None of the three has been roasted: they are where the
first batch starts, and the numbers change with what that batch does.**

## The recipe and the beans (26 Dec 2026)

- **Recipe "Claude - Polar Expresso Holiday Blend"** was made in RoasTime from the first
  roast with the app's own "Create Recipe" (steps copied from the roast, IBTS triggered):
  preheat 270°C, start P8 F2 D9, F3 at 151.8°C, F4 at 175.3°C, P7 at 190.8°C, P6 and F5
  at 195.5°C, end alert at 214.4°C. Saved with `recipes.createRecipe()` in the page.
- In a recipe every condition of a step must hold (`events[n].every(...)`): "417.8°F &
  Time 8:00" means the temperature **and** the time. The end step's time is set to 8:00
  so that the temperature decides. The end step only sounds the alert: a person presses
  PRS.
- **Beans are not created in RoasTime.** "Manage Beans" opens roast.world, where the
  inventory lives (`/beans/new`: vendor, name, weight, cost); `beans.sync()` in the page
  brings it into the app. A roast is linked with
  `roasts.updateRoastFieldValue(uid, "beanId", <bean uid>)`, which takes its green weight
  off the bean's stock on roast.world.

## Recipes for the three new coffees (28 Dec 2026)

"Claude - Ethiopia Uraga Raro Boda", "Claude - Guatemala Xinabajul Donaldo Villatoro"
and "Claude - Colombia Loma Verde EA Decaf" were written into RoasTime from
`profiles/`: `recipes.creatingRecipeReplace(<recipe>)` then `recipes.createRecipe()` in
the page. A recipe cannot wait for the first crack mark, so each step uses the
profile's temperature, and the end alert is the profile's `if_no_mark` (205, 211 and
210°C). `ctl.py` is the one that counts from the marked first crack.

A recipe saved this way lists its `events` as text in `recipes.recipes` until it is
opened (`getViewRecipe`), where they are a list again like the Polar recipe's. None of
the three has been loaded on the roaster yet.

Each recipe's country was set with `getViewRecipe(uid)`, `viewRecipe.country = ...`,
`updateViewRecipeOnlyDetails()`. On roast.world a bean's details (process, elevation,
varietal) belong to the vendor's entry and cannot be edited from an inventory; only the
stock can ("Create Adjustment": weight, cost, comment), and it refuses a weight of 0, so
a cost cannot be added without changing the weight.

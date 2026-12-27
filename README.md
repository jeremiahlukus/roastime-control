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
- `ctl.py`: the controller. Polls every 2 seconds, logs every 15, applies each step of the
  profile when the IBTS reaches its temperature, confirms each setting from the roaster's
  own report, adds power if the batch is behind pace, and exits with a `NOTIFY` line at
  moments the operator should hear about (ready to charge, roast started, first crack
  near, close to the drop temperature, roast ended). Run it again to continue; progress is kept in
  `ctl_state.json` (delete it before a new roast).

## The profile in `ctl.py`

800 g of Sweet Maria's Polar Expresso Holiday Blend, aiming for Full City: preheat 270°C,
charge at P8 F2 D9, first crack near 9:00 to 9:45, drop at first crack + 17°C on the IBTS.

| IBTS | Power | Fan |
|---|---|---|
| charge | P8 | F2 |
| 150°C | P8 | F3 |
| 175°C | P8 | F4 |
| 190°C | P7 | F4 |
| 199°C or first crack marked | P6 | F5 |

At the drop temperature the controller presses PRS, which ends the roast and starts
cooling. A person still opens the door to let the beans out.

First run, 26 Dec 2026: yellowing 4:25, first crack 8:20 at IBTS 195°C, ended 10:57 at
IBTS 214°C (2:37 of development, 24% of the roast).

Edit `STEPS`, `PACE` and the charge settings in `ctl.py` for another coffee or batch size.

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

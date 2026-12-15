# Hikari on the iPhone (Siri Shortcut)

The room hub answers the phone on port 47332. It does lights, music and routines itself,
and passes everything else to PC Hikari when the PC is on, or to the free brains when it's off.

## 1. Find the token (once)

On the Nano, after updating:

    journalctl -u jarvis-hub --no-pager | grep "phone API"

It prints `phone API on port 47332 (token: ...)`. To pick your own token, put
`PHONE_TOKEN=...` in `~/.jarvis-hub/keys.env` and restart the hub.

## 2. Reach the hub away from home (free, private)

Install Tailscale on the Nano and the iPhone, signed in to the same account:

    wget -qO- https://tailscale.com/install.sh | sh
    sudo tailscale up

On the iPhone, get Tailscale from the App Store and sign in. The Tailscale app shows the
Nano's address (100.x.x.x). At home without Tailscale, the Nano's Wi-Fi address works too.

## 3. Make the Shortcut

In the Shortcuts app, new shortcut named **Hikari**:

1. **Dictate Text** (stop listening: After Pause).
2. **Get Contents of URL**: `http://100.x.x.x:47332/ask`, Method **POST**,
   Headers `Authorization` = `Bearer YOUR_TOKEN`, Request Body **JSON** with
   `text` = *Dictated Text*.
3. **Get Dictionary Value** `reply` from *Contents of URL*.
4. **Speak Text** *Dictionary Value* (or **Show Result**).

Say **"Hey Siri, Hikari"**, then talk. Add it to the Action Button or Back Tap
(Settings > Accessibility > Touch > Back Tap) for one press.

## 4. Web app

The hub also serves a home-screen web app with an animated orb, voice hold-to-talk,
spoken replies, and chat history. Safari needs HTTPS for the microphone, so turn on
Tailscale Serve once on the Nano:

    sudo tailscale serve --bg 47332

Then on the iPhone, open `https://<nano-name>.<tailnet>.ts.net` in Safari, enter your
phone token when asked, and tap **Share > Add to Home Screen**.

## 5. Let the hub know when you're home (once)

The hub only answers in the room while your phone is home. It never guesses "away" from nothing:
until one of these is set up, it answers as before.

**Arrive/leave Shortcuts (main signal).** Shortcuts app > Automation > **+** > **Arrive** >
choose your home > **Run Immediately** (turn off "Notify When Run") > action
**Get Contents of URL**: `http://<nano Wi-Fi or 100.x address>:47332/presence`, Method **POST**,
header `Authorization` = `Bearer YOUR_TOKEN`, Request Body **JSON** `state` = `home`.
Make a second one with **Leave** and `state` = `away` (use the Tailscale 100.x address here,
since you're off the Wi-Fi by then).

**Home Wi-Fi (backup).** On the iPhone: Settings > Wi-Fi > (i) on your network > Private Wi-Fi
Address: **Fixed** (or Off). Note the IP and Wi-Fi address shown there, reserve that IP in the
router if you can, then on the Nano add to `~/.jarvis-hub/keys.env`:

    PHONE_IP=192.168.x.x
    PHONE_MAC=aa:bb:cc:dd:ee:ff

Seeing the phone on the Wi-Fi marks you home. The hub nudges a sleeping iPhone so it answers, and with
PHONE_MAC set it follows the phone to a new IP. A sleeping iPhone can still be missed now and then, so silence
only counts as "out" (after 90 min, `HUB_PHONE_AWAY_MIN`) when no Leave Shortcut is set up.

**By voice.** "I'm leaving" marks you out; "Hikari, I'm home" (or "daddy's home") marks you home,
also when the hub is otherwise staying quiet. A request from the web app on the home Wi-Fi does too.

While you're out: reminders go to Telegram instead of the speaker, and "update me" lists when you
left and got home. `HUB_PHONE_GATE=0` in keys.env keeps the hub answering in the room while you're out.

## 6. Scenes, Home Screen widget, more Shortcuts

**Scenes.** The half-moon button in the app opens Scenes: tap one to run it (built-in routines plus your own),
x deletes one of yours, the form adds one (light colour/brightness or off, music to play or stop). By voice:
"make a scene called gaming with purple lights at 40% and play synthwave", then "gaming scene",
"what scenes do I have", "delete the gaming scene". Saved on the hub in `~/.jarvis-hub/scenes.json`.

**Scene Shortcut / Home Screen icon.** `https://<nano>/?scene=movie` runs a scene when opened (long-press the
app icon too: Movie scene, Focus scene). In Shortcuts: **Get Contents of URL** `https://<nano>/scenes`,
Method POST, Headers `Authorization: Bearer <token>`, Request Body JSON `run` = `movie`. "Hey Siri, movie time".

**Widget (free Scriptable app).** Install Scriptable, open `https://<nano>/hikari-widget.js` in Safari, copy
it into a new Scriptable script, set `HUB` and `TOKEN` at the top, run it once. Then long-press the Home Screen >
**+** > Scriptable > small widget > pick the script. Shows the next event / timer / alert, actions waiting,
where you are, PC on/off, hub temperature. Widget Parameter = a scene name turns the tap into that scene.

**Status for Siri.** `GET /widget` (same token) returns JSON; `headline` is one sentence ("Next: Math at
11:00 AM · 2 waiting"). Shortcut: Get Contents of URL > Get Dictionary Value `headline` > Speak Text.

## 7. Push notifications

Re-run `install_nano.sh` once (it adds `pywebpush`). Open Hikari **from the Home Screen** (not Safari), Settings
(gear) > Notifications > **turn on**, allow, then **test**. Anything the hub would send to Telegram (important
email, reminders while you're out, alerts) now also pops up from the app; Telegram keeps working as the backup.
`WEB_PUSH=0` in keys.env turns push off.

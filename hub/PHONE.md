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

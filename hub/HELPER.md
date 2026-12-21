# Second Jetson Nano: Hikari's helper

Two Nano 2GB boards can't add up into one bigger brain: each has its own 2 GB, and splitting a model
over the network (llama.cpp RPC) is slower than one board for small models, and big ones don't fit
even split. So the second Nano takes work off the main room hub instead:

| Job | When |
|---|---|
| Local brain (Gemma 3 1B in llama.cpp, Docker) | Internet down, or every free cloud brain failed. Before: fixed commands only |
| Speech-to-text (Whisper base.en) | Groq Whisper rate-limited or offline. The main hub no longer loads its own tiny model |
| Telegram standby | Main hub silent for 3 min: the helper answers his Telegram until it's back |

The main hub finds it by itself, pairs once, says hello every 30 s and hands over the free keys
(never Claude). If the helper dies, the hub works exactly as before. Ask the hub "is the helper on?".

## Setup (ziad, one time)
1. Flash the second Nano with the same JetPack 4 image and finish the first-boot setup (any user name).
2. Plug an Ethernet cable from the main hub's Ethernet port to the helper's (no second Wi-Fi adapter needed).
   Or plug the helper into the router instead and skip step 3.
3. On the **main hub**: `bash ~/Jarvis/hub/link_helper.sh` (shares its Wi-Fi with the helper over the cable).
4. On the **helper** (keyboard + screen, or `ssh` from the main hub: `ssh <user>@10.42.0.<n>`):
   `wget -qO- https://raw.githubusercontent.com/yadgv/Jarvis/main/hub/install_helper.sh | bash`
5. Power: both boards on their own 5V 3A USB-C supplies.

## Split hub: camera Nano + AI Nano (optional)
Dec 21: no helper pairing needed. The camera Nano finds the AI Nano on the cable by itself, and the two use
the phone token to talk, so copy `~/.jarvis-hub/phone_token` and `~/.jarvis-hub/hub.json` from the camera Nano
to the AI Nano (same phone link and PC pairing on both).
The main hub ran out of RAM and power with the webcam, GPU poses and projector on top of the voice loop.
Split them with one line in each board's `~/.jarvis-hub/keys.env`:

| Board | keys.env | Runs |
|---|---|---|
| A (Wi-Fi, webcam, projector) | `HUB_ROLE=camera` | camera, hikari-vision, desk/wall projector, phone app + PC front door, Telegram only while B is down |
| B (helper, on the cable) | `HUB_ROLE=ai` | helper (local brain, Whisper) + the whole voice hub: wake word, brains, Telegram, mail, agency, mind |

How it works: A passes every phone/PC request except `/camera*`, `/projector`, `/peer` to B over the cable.
B sends camera/projector/deal sentences to A (`POST /peer`); A sends gestures, hand control and anything
it wants said to B. Both use the helper pairing token. If B is down, A answers the phone, PC and Telegram
itself (no voice: the speakerphone is on B); B without A just has no camera.
A also does B's look at the home Wi-Fi (B is behind A's NAT): the Govee light's LAN scan and the phone's
Wi-Fi/MAC check. A sends the desk sensor's readings to B once a second, so the desk logic (light, welcome back,
debrief, held reminders, wake gate) runs on B; A only runs it while B is down. B tells A home/away.

Setup (after the helper steps above work):
1. Move the EMEET speakerphone (and any mute button) to B. The OLED and LD2410C desk sensor can stay on A: A runs the desk sensor (welcome back, lights, debrief spoken on B) and its OLED mirrors B's listening/thinking/speaking.
2. On A: `scp ~/.jarvis-hub/{keys.env,hub.json,phone_token} <user>@10.42.0.<n>:~/.jarvis-hub/` (B then
   answers as the same hub, so the PC and phone app need no re-pairing).
3. On B: first add `HUB_ROLE=ai` to `~/.jarvis-hub/keys.env`, then `bash ~/Jarvis/hub/install_nano.sh` (installs
   jarvis-hub there too; with the role set it skips the camera's GPU vision, which would eat B's RAM, and B never
   starts as a second full hub).
4. On A: add `HUB_ROLE=camera` to keys.env. Restart both: `sudo systemctl restart jarvis-hub`.
   Already installed B without the role? Add it and re-run install_nano.sh on B (turns hikari-vision off there).
5. Back to one board: delete the `HUB_ROLE` lines (or `HUB_ROLE=all`) and restart.
B finds A at 10.42.0.1 (link_helper.sh); set `HUB_PEER=<address>` on B if yours differs.

Log: `journalctl -u jarvis-hub -f` on each board shows `role camera|ai` at start and `split hub:` lines.
Log: `journalctl -u jarvis-helper -f` (helper), `docker logs hikari-llm` (its brain).
Pair with a different hub: on the helper `rm ~/.jarvis-helper/token && sudo systemctl restart jarvis-helper`.
Smarter but slower brain: `HELPER_MODEL=ggml-org/Qwen3-1.7B-GGUF:Q4_K_M bash install_helper.sh`.

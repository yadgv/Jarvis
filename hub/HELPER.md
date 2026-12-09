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

Log: `journalctl -u jarvis-helper -f` (helper), `docker logs hikari-llm` (its brain).
Pair with a different hub: on the helper `rm ~/.jarvis-helper/token && sudo systemctl restart jarvis-helper`.
Smarter but slower brain: `HELPER_MODEL=ggml-org/Qwen3-1.7B-GGUF:Q4_K_M bash install_helper.sh`.

# Wake words: "Hey Nour" and "Hey Hikari"

Calling just the name ("Nour", "Hikari", "يا نور") already works with no setup:
a short word said on its own is checked by Whisper (`WAKE_ON_NAME`).

For an always-on, faster wake word, train two openWakeWord models (free, about
an hour each on Google Colab, no recordings needed):

1. Open the "automatic model training" Colab notebook linked from
   https://github.com/dscripka/openWakeWord#training-new-models
2. Set the target phrase to `hey nour`, run all cells, download the `.onnx` file.
3. Do it again with `hey hikari`.
4. Save them here as `hey_nour.onnx` and `hey_hikari.onnx`, then restart.

"Hey Nour" switches him to Arabic, "Hey Hikari" to English. "Hey Hikari" keeps
working too until you remove `WAKE_WORD_MODEL` from config.py.

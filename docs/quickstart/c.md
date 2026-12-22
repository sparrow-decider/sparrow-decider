# Quickstart: the C library anywhere

`c/sparrow` is one C99 source file and one header. It needs only libm, and it works on desktops,
Linux boards and microcontrollers.

```bash
python c/tools/pack.py python/sparrow_decider/models/sparrow-nano-general-v1.1.sparrow -o nano.spb
# or as a C array to compile in:
python c/tools/pack.py ... -o nano.spb --header nano_model.h --symbol nano_model
```

Save this as `main.c`:

```c
#include <stdio.h>
#include <stdlib.h>
#include "sparrow.h"

static sparrow_model m;
static sparrow_ctx ctx;   /* working memory; keep it static */

int main(void) {
    FILE *f = fopen("nano.spb", "rb");
    if (!f) { puts("nano.spb is not here"); return 1; }
    fseek(f, 0, SEEK_END);
    size_t len = (size_t)ftell(f);
    rewind(f);
    void *blob = malloc(len);   /* it must stay in memory while the model is used */
    if (!blob || fread(blob, 1, len, f) != len || sparrow_load(&m, blob, len) != SPARROW_OK) { puts("cannot load nano.spb"); return 1; }
    fclose(f);

    const char *state = "User: I was charged twice for order 1182, I want my money back";
    const sparrow_option opts[] = {{"flights", "search and book flights"}, {"refunds", "refund a payment"},
                                   {"weather", "forecasts for a city"}};
    const char *levels[] = {"can wait", "today", "right now"};
    float conf;
    int k = sparrow_choice(&m, &ctx, state, "Which tool fits this request?", opts, 3, &conf);
    printf("tool: %s (confidence %.2f)\n", k >= 0 ? opts[k].name : "none", conf);
    float level = sparrow_score(&m, &ctx, state, "How urgent is this?", levels, 3, &conf);
    printf("urgency: %.2f of 2 (confidence %.2f)\n", level, conf);
    printf("upset: %.2f\n", sparrow_noul(&m, &ctx, state, "Is the user upset?"));
    return 0;
}
```

Compile it in the top folder of the repository, and run it:

```bash
cc -std=c99 -O3 -ffast-math -Ic/sparrow/include main.c c/sparrow/src/sparrow.c -lm -o decide
./decide
```

```text
tool: refunds (confidence 0.97)
urgency: 1.77 of 2 (confidence 0.58)
upset: 0.38
```

## Build options

| Macro | Default | Effect |
|---|---|---|
| `SPARROW_MAX_DIM` | 256 | embedding width the context is sized for. Use 128 for nano to halve RAM |
| `SPARROW_MAX_HIDDEN` | 384 | MLP width the context is sized for |
| `SPARROW_MAX_OPTIONS` | 16 | most options per question |
| `SPARROW_INT8_ACT` | 0 | int8 activations: faster on integer SIMD, 99.3% the same argmax in our tests. On the ESP32-S3 the component uses the PIE vector unit (ESP-NN kernel) |
| `SPARROW_BATCH` | 8 | options scored per pass over the MLP weights |

## Speed on a microcontroller

- `sparrow_move_mlp(&m, buf, sparrow_mlp_bytes(&m))` copies the MLP weights (the part read on every
  question) into fast RAM, such as internal SRAM on an ESP32-S3.
- `python c/tools/pack.py MODEL -o nano.spb --balance` folds per-block gains into the weights, so the int8 path
  needs one dot product per row.
- The settings behind the ESP32-S3 numbers in the [board guide](esp32.md) are in `c/examples/esp32s3_bench`:
  int8 + SIMD, a 64 KB data cache, the blob copied to PSRAM, and the MLP in internal RAM.

- **Compiler flags:** build with `-O3 -ffast-math` (the CMake file does).
- **Parity:** answers match the Python runtime to within 1e-5. `python c/tests/parity.py MODEL`
  checks this on your machine.

## Text handling

- The tokenizer is BERT-uncased WordPiece.
- Normalisation is exact for ASCII and Latin-1/Latin Extended-A.
- Other scripts pass through without case folding.

**Next:** [ESP32-S3 guide](esp32.md) · [Limits](../limits.md)

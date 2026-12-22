# Quickstart: ESP32-S3 (sparrow-nano on a microcontroller)

The C runtime reads a packed model straight from flash. It needs no malloc and about 73 KB of static
working memory (72,704 bytes with the sizes the example sets for the nano models). With `sparrow-nano-robot-v1.2` the whole
example firmware is 1.52 MB of flash. MEASURED with ESP-IDF v5.4.1.

## Speed on a real board

MEASURED on one ESP32-S3 (240 MHz, 16 MB flash, 8 MB PSRAM) with `bench/esp32/`. The text rows are 155
decisions: RobotBench and 100 MASSIVE intent cases.

| Model | Median | 95th percentile | Same answer as the computer |
|---|--:|--:|--:|
| `sparrow-nano-general-v1.1`, text | 3.8 ms | 8.0 ms | 152 of 155 |
| `sparrow-nano-robot-v1.2`, text | 3.5 ms | 7.4 ms | 150 of 155 |
| `sparrow-pico-rover-v1.1`, numbers, 5 actions | 9.3 µs, or 14.3 µs with probabilities | | 256 of 256 |

The last column is agreement, not accuracy. The mismatches are 8-bit rounding near ties. These times need the
settings in `c/examples/esp32s3_bench`: 8-bit vector maths, a 64 KB data cache, the model in PSRAM and the
MLP weights in internal RAM.

## Hardware

- **Recommended board:** ESP32-S3-DevKitC-1-N16R8 (16 MB flash, 8 MB PSRAM).
- **Other ESP32-S3 boards:** any board with 4 MB or more of flash works for nano. PSRAM is optional.
- **4 MB boards:** set the `factory` partition in `partitions.csv` to `3M`. The example ships with
  `12M`, so micro (8.9 MB) also fits on 16 MB boards. Micro is wider, so give it more working memory, about 149 KB:
  `idf.py -DSPARROW_MAX_DIM=256 -DSPARROW_MAX_HIDDEN=384 build`.

## Build and flash

```bash
# 1. ESP-IDF v5.4 (https://docs.espressif.com/projects/esp-idf/en/v5.4/esp32s3/get-started/)
. $IDF_PATH/export.sh

# 2. pack a model into the example
pip install -e .                      # for the packer
python c/tools/pack.py python/sparrow_decider/models/sparrow-nano-robot-v1.2.sparrow \
    -o c/examples/esp32s3_robot/main/model.spb

# 3. build, flash, watch
cd c/examples/esp32s3_robot
idf.py set-target esp32s3
idf.py build flash monitor
```

You should see each decision with its time. This is the output of the steps above in QEMU, with the times left out:

```
sparrow_load rc=0  blob 1289948 bytes  V=8192 D=128 hidden=64 kv=1  ctx 72704 bytes
[ ... ms] battery: 6%|front_obstacle_m: 7.0|goal_m: 30|path: clear     -> dock (confidence 0.94)
[ ... ms] battery: 73%|front_obstacle_m: 0.2|goal_m: 15|path: blocked  -> stop (confidence 0.99)
[ ... ms] battery: 81%|front_obstacle_m: 6.0|goal_m: 12|path: clear    -> replan (confidence 0.19)
[ ... ms] operator: grab that blue bottle                              -> pick (confidence 0.97)
[ ... ms] operator: head over to loading bay 3                         -> navigate (confidence 0.20)
[ ... ms] overheating? P(true)=1.00
[ ... ms] urgency 1.49 / 3 (confidence 0.43)
[pico ... us] battery 6%, clear path -> dock (p=0.81), need_charge P(true)=0.66
[pico] battery 80%, obstacle 0.2 m -> stop (p=0.55)
```

The third answer is wrong: the path is clear, so `continue` fits. Its confidence is 0.19. Treat an answer with a low
confidence as "not sure" and fall back to a safe action.

The example also runs a compiled sparrow-pico model (`main/sparrow_pico_rover.h`) for comparison.

## No board yet? Use QEMU

Espressif's QEMU runs the same firmware. Timings there are not real-board timings.

```bash
python $IDF_PATH/tools/idf_tools.py install qemu-xtensa
cd c/examples/esp32s3_robot/build
esptool.py --chip esp32s3 merge_bin --fill-flash-size 16MB -o qemu_flash.bin @flash_args
QEMU=$(find "${IDF_TOOLS_PATH:-$HOME/.espressif}/tools/qemu-xtensa" -name qemu-system-xtensa -type f | head -1)
"$QEMU" -nographic -machine esp32s3 -drive file=qemu_flash.bin,if=mtd,format=raw
```

Stop it with Ctrl+A, then X. The `find` line is there because `export.sh` does not always put QEMU on the PATH.

- **PSRAM:** QEMU has no octal PSRAM. The example sets `CONFIG_SPIRAM_IGNORE_NOTFOUND=y`, so it
  boots without it. The model does not need PSRAM.

## Use it in your own project

Add `c/sparrow` as a component, then:

```c
#include "sparrow.h"

extern const uint8_t model_start[] asm("_binary_model_spb_start");
extern const uint8_t model_end[]   asm("_binary_model_spb_end");
static sparrow_model model;
static sparrow_ctx ctx;

void app_main(void) {
    sparrow_load(&model, model_start, model_end - model_start);
    sparrow_option opts[] = {{"pick", "pick up an object"}, {"navigate", "move somewhere"},
                             {"speak", "answer the person"}};
    float conf;
    int k = sparrow_choice(&model, &ctx, "operator: bring me the red mug", "Which skill?", opts, 3, &conf);
}
```

- **Component:** in `CMakeLists.txt`, set
  `EXTRA_COMPONENT_DIRS` to `path/to/sparrow-decider/c/sparrow`.
- **Working memory:** copy the `SPARROW_MAX_DIM` and `SPARROW_MAX_HIDDEN` lines from the example's `CMakeLists.txt`.
  Without them it is sized for the widest model, about 149 KB.
- **Embedding the model:** in `main/CMakeLists.txt`, add `EMBED_FILES "model.spb"` and
  `REQUIRES sparrow`.

**Next:** [Compile one fixed decision with pico](pico.md) · [Limits](../limits.md)

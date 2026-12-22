/* One decision from five readings. Plain C99. It returns a suggestion and controls nothing. */
#pragma once
#include "generated/sparrow_pico_drone.h"

static inline float drone_clamp(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

/* Index into drone_action_options, or -1 when a reading is missing (NaN, infinite) or the mode is unknown.
 * Without this check a missing reading can come out as "continue". Do not build with -ffast-math. */
static inline int drone_decide(drone_state s, float probs[DRONE_ACTION_N]) {
    if (!isfinite(s.battery_v) || !isfinite(s.tilt_deg) || !isfinite(s.link_age_s) || !isfinite(s.thrust) ||
        (int)s.mode < 0 || (int)s.mode > DRONE_MODE_FAULT) return -1;
    s.battery_v = drone_clamp(s.battery_v, 3.0f, 4.4f);
    s.tilt_deg = drone_clamp(s.tilt_deg, 0.f, 90.f);
    s.link_age_s = drone_clamp(s.link_age_s, 0.f, 10.f);
    s.thrust = drone_clamp(s.thrust, 0.f, 1.f);
    drone_action(&s, probs);
    int best = 0;
    for (int i = 1; i < DRONE_ACTION_N; i++) if (probs[i] > probs[best]) best = i;
    return best;
}

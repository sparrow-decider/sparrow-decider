/* Runs the C model on a computer. One state a line: battery_v tilt_deg link_age_s thrust mode
 *   cc -std=c99 -O2 examples/drone/host_main.c -lm -o drone && echo "3.45 5 0.1 0.5 hover" | ./drone */
#include <stdio.h>
#include <string.h>

#include "drone_decide.h"

int main(void) {
    static const char *const modes[] = {"idle", "takeoff", "hover", "manual", "land", "fault"};
    char mode[16];
    float b, t, a, th, p[DRONE_ACTION_N];
    while (scanf("%f %f %f %f %15s", &b, &t, &a, &th, mode) == 5) {
        int m = 5;
        while (m >= 0 && strcmp(mode, modes[m])) m--;
        int d = drone_decide((drone_state){b, t, a, th, (drone_mode_t)m}, p);
        if (d < 0) { puts("nodata"); continue; }
        printf("%s %.6f %.6f %.6f %.6f\n", drone_action_options[d], p[0], p[1], p[2], p[3]);
    }
    return 0;
}

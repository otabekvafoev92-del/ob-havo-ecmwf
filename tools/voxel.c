// A 3D terrain renderer for the mountain video (tools/mtn3d.py): the «voxel space» way — the height map is walked from the camera outwards,
// row by row of distance, and each screen column is filled from the projected height up to what has been drawn already (nearer hills hide farther ones).
// The colour comes from a colour map of the same grid (relief tints, hill shading, snow and weather already blended in). Far away it fades into the haze.
// gcc -O3 -march=native -ffast-math -shared -fPIC -o voxel.so voxel.c
#include <math.h>
#include <stdint.h>
#include <stddef.h>

static inline float bil(const float *z, int W, int H, float x, float y) {
    if (x < 0) x = 0; if (y < 0) y = 0; if (x > W - 1.001f) x = W - 1.001f; if (y > H - 1.001f) y = H - 1.001f;
    int i = (int)x, j = (int)y; float fx = x - i, fy = y - j; const float *r0 = z + (size_t)j * W + i, *r1 = r0 + W;
    return (r0[0] * (1 - fx) + r0[1] * fx) * (1 - fy) + (r1[0] * (1 - fx) + r1[1] * fx) * fy;
}

// z: H×W heights (m); col: H×W×3 uint8; img: SH×SW×3 uint8 (sky already painted); depth: SH×SW float (out, distance, for labels)
// cam: x, y (grid cells), h (m), yaw (radians, 0 = north/up the grid, clockwise), pitch: horizon row; scale: px per (m / cell) ; zs: m → cells
void render(const float *z, const uint8_t *col, int W, int H, uint8_t *img, float *depth, int SW, int SH,
            float cx, float cy, float ch, float yaw, float horizon, float scale, float zs, float dmax, float fov,
            float hr, float hg, float hb, float haze0) {
    float ybuf[8192]; for (int i = 0; i < SW; i++) ybuf[i] = SH;
    float sy = sinf(yaw), cyw = cosf(yaw), tf = tanf(fov / 2);
    float dz = 0.6f;
    for (float d = 1.0f; d < dmax; d += dz) {
        // the line of points at distance d, across the view
        float lx = cx + d * (sy - cyw * tf), ly = cy - d * (cyw + sy * tf);
        float rx = cx + d * (sy + cyw * tf), ry = cy - d * (cyw - sy * tf);
        float stx = (rx - lx) / SW, sty = (ry - ly) / SW;
        float hz = d / dmax; float haze = haze0 + (1 - haze0) * hz * hz; if (haze > 1) haze = 1;
        float k = scale / d;
        for (int i = 0; i < SW; i++) {
            float x = lx + stx * i, y = ly + sty * i;
            if (x < 0 || y < 0 || x >= W - 1 || y >= H - 1) continue;
            float hgt = bil(z, W, H, x, y);
            int yt = (int)((ch - hgt) * zs * k + horizon); if (yt < 0) yt = 0;
            if (yt >= ybuf[i]) continue;
            int xi = (int)x, yi = (int)y; float fx = x - xi, fy = y - yi;   // the colour bilinear too: no blocks near the camera
            const uint8_t *c0 = col + ((size_t)yi * W + xi) * 3, *c1 = c0 + 3, *c2 = c0 + (size_t)W * 3, *c3 = c2 + 3; float cc[3];
            for (int q = 0; q < 3; q++) cc[q] = (c0[q] * (1 - fx) + c1[q] * fx) * (1 - fy) + (c2[q] * (1 - fx) + c3[q] * fx) * fy;
            float r = cc[0] * (1 - haze) + hr * haze, g = cc[1] * (1 - haze) + hg * haze, b = cc[2] * (1 - haze) + hb * haze;
            for (int yy = yt; yy < (int)ybuf[i]; yy++) { uint8_t *p = img + ((size_t)yy * SW + i) * 3; p[0] = (uint8_t)r; p[1] = (uint8_t)g; p[2] = (uint8_t)b; depth[(size_t)yy * SW + i] = d; }
            ybuf[i] = yt;
        }
        dz = 0.6f + d * 0.004f;   // finer steps near the camera
    }
}

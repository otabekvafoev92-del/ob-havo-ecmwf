/* OSMON LIVE · the 3D terrain renderer (heightfield ray marching), called from Python through ctypes.
   The scene: a height grid (km, vertical exaggeration applied by the caller), an albedo texture (the same grid, RGB, borders drawn into it),
   a fog layer (per cell: the fog's top surface in km and its extinction in 1/km). Per pixel: march the ray over the heights, refine the hit,
   light it with the sun (Lambert + sky ambient + a soft shadow ray), add the aerial perspective; inside the fog layer accumulate extinction
   and in-scattered light (the fog fills the valleys and flows round the slopes by itself, because it is a layer up to a height).
   Output: RGB float (0..1, linear-ish) and the depth (km, 1e9 for the sky). Build: gcc -O3 -march=native -ffast-math -shared -fPIC -fopenmp */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct { int W, H; float dx; const float *h; const uint8_t *alb; const float *ftop; const float *fsig; const float *cb; const float *ct; const float *cs; } Scene;

static inline float clampf(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
static inline float hget(const Scene *S, int i, int j) { if (i < 0) i = 0; if (j < 0) j = 0; if (i >= S->W) i = S->W - 1; if (j >= S->H) j = S->H - 1; return S->h[(size_t)j * S->W + i]; }
static inline float bil(const Scene *S, const float *g, float x, float y) {   /* x, y in km from the grid origin (x east, y south) */
  float fx = x / S->dx, fy = y / S->dx; int i = (int)floorf(fx), j = (int)floorf(fy); float u = fx - i, v = fy - j;
  if (i < 0) { i = 0; u = 0; } if (j < 0) { j = 0; v = 0; } if (i >= S->W - 1) { i = S->W - 2; u = 1; } if (j >= S->H - 1) { j = S->H - 2; v = 1; }
  const float *a = g + (size_t)j * S->W + i; return (a[0] * (1 - u) + a[1] * u) * (1 - v) + (a[S->W] * (1 - u) + a[S->W + 1] * u) * v;
}
static inline float height(const Scene *S, float x, float y) {
  if (x < 0 || y < 0 || x > (S->W - 1) * S->dx || y > (S->H - 1) * S->dx) return -0.5f;   /* beyond the grid: low flat ground, fading into haze */
  return bil(S, S->h, x, y);
}
static inline void albedo(const Scene *S, float x, float y, float *c) {
  float fx = x / S->dx, fy = y / S->dx; int i = (int)floorf(fx), j = (int)floorf(fy); float u = fx - i, v = fy - j;
  if (i < 0) { i = 0; u = 0; } if (j < 0) { j = 0; v = 0; } if (i >= S->W - 1) { i = S->W - 2; u = 1; } if (j >= S->H - 1) { j = S->H - 2; v = 1; }
  for (int k = 0; k < 3; k++) {
    const uint8_t *a = S->alb + ((size_t)j * S->W + i) * 3 + k; int s = S->W * 3;
    c[k] = ((a[0] * (1 - u) + a[3] * u) * (1 - v) + (a[s] * (1 - u) + a[s + 3] * u) * v) / 255.f;
  }
}

/* cam: pos(3), forward(3), right(3), up(3), tan(fov/2) — sun(3, unit, pointing TO the sun), fog drift (2, km), fog time, haze (1/km) */
void render(int W, int H, float dx, const float *h, const uint8_t *alb, const float *ftop, const float *fsig, const float *cb, const float *ct, const float *cs,
            const float *cam, const float *sun, const float *drift, float haze, int OW, int OH, float *rgb, float *depth) {
  Scene S = { W, H, dx, h, alb, ftop, fsig, cb, ct, cs };
  const float ox = cam[0], oy = cam[1], oz = cam[2], tf = cam[12];
  const int baked = sun[3] > 0.5f;
  const float fw[3] = { cam[3], cam[4], cam[5] }, rt[3] = { cam[6], cam[7], cam[8] }, up[3] = { cam[9], cam[10], cam[11] };
  const float maxx = (W - 1) * dx, maxy = (H - 1) * dx;
  const float sky0[3] = { 0.78f, 0.85f, 0.93f }, sky1[3] = { 0.42f, 0.60f, 0.82f };
  const float fogc[3] = { 0.93f, 0.94f, 0.96f };
  #pragma omp parallel for schedule(dynamic, 4)
  for (int py = 0; py < OH; py++) {
    for (int px = 0; px < OW; px++) {
      float sx = (2.f * (px + 0.5f) / OW - 1.f) * tf * OW / (float)OH, sy = (1.f - 2.f * (py + 0.5f) / OH) * tf;
      float d[3] = { fw[0] + rt[0] * sx + up[0] * sy, fw[1] + rt[1] * sx + up[1] * sy, fw[2] + rt[2] * sx + up[2] * sy };
      float n = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); d[0] /= n; d[1] /= n; d[2] /= n;
      float T = 1.f, acc[3] = { 0, 0, 0 };            /* the fog's transmittance and its in-scattered light */
      uint32_t hs = (uint32_t)(px * 1973 + py * 9277 + 26699) * 0x9E3779B1u; hs ^= hs >> 15; float jit = (hs & 1023) / 1023.f;
      float t = 0.05f, hit = -1.f;
      if (oz > sun[4] && d[2] < 0) t = fmaxf(t, (oz - sun[4]) / -d[2]);     /* skip straight to the top of the relief and clouds */
      else if (oz > sun[4] && d[2] >= 0) t = 1e9f; float lastt = t, lastd = 1e9f;
      for (int it = 0; it < 1400 && t < 5200.f; it++) {
        float x = ox + d[0] * t, y = oy + d[1] * t, z = oz + d[2] * t;
        if ((x < 0 || y < 0 || x > maxx || y > maxy) && d[2] >= 0) break;
        float hh = (x < 0 || y < 0 || x > maxx || y > maxy) ? -0.5f : height(&S, x, y);
        float above = z - hh;
        if (above < 0) { hit = t; break; }
        float step = fmaxf(0.05f + t * 0.00025f, above * 0.55f);
        if (cs && x >= 0 && y >= 0 && x <= maxx && y <= maxy) {          /* the cloud deck: between its base and top, patchy */
          float cx2 = x + drift[0] * 2.f, cy2 = y + drift[1] * 2.f;
          float s2 = bil(&S, S.cs, cx2, cy2);
          if (s2 > 0.001f) {
            float b2 = bil(&S, S.cb, cx2, cy2), t2 = bil(&S, S.ct, cx2, cy2);
            if (z > b2 && z < t2) {
              step = fminf(step, 0.25f) * (0.6f + 0.8f * jit);
              float mid = (z - b2) / (t2 - b2); float prof = clampf(mid * 4.f, 0, 1) * clampf((1.f - mid) * 3.f, 0, 1);
              float a = 1.f - expf(-s2 * prof * step);
              float lit = 0.62f + 0.38f * mid;                      /* the base is grey, the top white */
              const float cc[3] = { 0.93f, 0.94f, 0.97f };
              for (int k = 0; k < 3; k++) acc[k] += T * a * cc[k] * lit;
              T *= 1.f - a; if (T < 0.01f) { hit = t; break; }
            } else if (z > t2 && d[2] < 0) step = fminf(step, fmaxf(0.25f, (z - t2) * 0.8f));
            else if (z < b2 && d[2] > 0) step = fminf(step, fmaxf(0.25f, (b2 - z) * 0.8f));
          }
        }
        float ft = (x < 0 || y < 0 || x > maxx || y > maxy) ? -9.f : bil(&S, S.ftop, x + drift[0], y + drift[1]);
        if (z < ft + 0.25f) step = fminf(step, 0.12f) * (0.6f + 0.8f * jit);   /* fine steps in and near the fog */
        if (z < ft) {
          float sg = bil(&S, S.fsig, x + drift[0], y + drift[1]);
          float edge = clampf((ft - z) / 0.08f, 0, 1);   /* the fog's top is soft */
          float dens = sg * edge;
          float a = 1.f - expf(-dens * step);
          float gx2 = bil(&S, S.ftop, x + drift[0] + 1.5f, y + drift[1]) - bil(&S, S.ftop, x + drift[0] - 1.5f, y + drift[1]);
          float gy2 = bil(&S, S.ftop, x + drift[0], y + drift[1] - 1.5f) - bil(&S, S.ftop, x + drift[0], y + drift[1] + 1.5f);
          float top = clampf(1.f - (ft - z) / 0.35f, 0, 1);              /* near the top: lit by the sun; deeper: greyer */
          float lit = (0.74f + 0.26f * top) * (1.f + top * clampf(-(gx2 * sun[0] + gy2 * sun[1]) * 6.f, -0.12f, 0.12f));
          for (int k = 0; k < 3; k++) acc[k] += T * a * fogc[k] * lit;
          T *= 1.f - a; if (T < 0.01f) { hit = t; break; }
        }
        lastt = t; lastd = above; t += step;
      }
      float col[3];
      if (hit > 0 && T >= 0.01f) {
        float lo = lastt, hi = hit;                       /* refine the hit */
        for (int r = 0; r < 6; r++) { float m = 0.5f * (lo + hi); float x = ox + d[0] * m, y = oy + d[1] * m, z = oz + d[2] * m; if (z - height(&S, x, y) < 0) hi = m; else lo = m; }
        t = hi; float x = ox + d[0] * t, y = oy + d[1] * t, z = height(&S, x, y);
        float e = dx * 0.75f;
        float nx = baked ? 0 : (height(&S, x - e, y) - height(&S, x + e, y)) / (2 * e), ny = (height(&S, x, y + e) - height(&S, x, y - e)) / (2 * e);
        /* y grows to the south: the normal's north component is the negative of the y gradient */
        float nn = sqrtf(nx * nx + ny * ny + 1.f); float N[3] = { nx / nn, ny / nn, 1.f / nn };   /* (east, north, up) */
        float ndl = fmaxf(0.f, N[0] * sun[0] + N[1] * sun[1] + N[2] * sun[2]);
        float sh = 1.f;                                   /* the soft shadow towards the sun */
        if (ndl > 0 && !baked) {
          float st = 0.3f;
          for (int k = 0; k < 64 && st < 80.f; k++) {
            float qx = x + sun[0] * st, qy = y - sun[1] * st, qz = z + 0.01f + sun[2] * st;   /* sun[1] points north = −y */
            if (qx < 0 || qy < 0 || qx > maxx || qy > maxy) break;
            float a2 = qz - height(&S, qx, qy); if (a2 < 0) { sh = 0.f; break; }
            sh = fminf(sh, 6.f * a2 / st); st += fmaxf(0.2f, a2 * 0.4f);
          }
          sh = clampf(sh, 0, 1); sh = sh * sh * (3.f - 2.f * sh);
        }
        float A[3]; albedo(&S, x, y, A);

        float out = fmaxf(fmaxf(-x, x - maxx), fmaxf(-y, y - maxy));     /* beyond the relief grid: fade into the haze */
        if (out > 0) { float f = clampf(out / 40.f, 0, 1); for (int k = 0; k < 3; k++) A[k] = A[k] * (1 - f) + 0.80f * f; }
        float amb = 0.42f + 0.18f * N[2];
        for (int k = 0; k < 3; k++) col[k] = baked ? A[k] : A[k] * (amb + 0.95f * ndl * (0.25f + 0.75f * sh));
        float hz = 1.f - expf(-t * haze);
        for (int k = 0; k < 3; k++) col[k] = col[k] * (1 - hz) + sky0[k] * hz;
        if (depth) depth[(size_t)py * OW + px] = t;
      } else {
        float el = clampf(d[2] * 3.f + 0.5f, 0, 1);
        for (int k = 0; k < 3; k++) col[k] = sky0[k] * (1 - el) + sky1[k] * el;
        if (depth) depth[(size_t)py * OW + px] = (hit > 0) ? t : 1e9f;
      }
      for (int k = 0; k < 3; k++) rgb[((size_t)py * OW + px) * 3 + k] = col[k] * T + acc[k];
    }
  }
}


/* the baked light: per grid cell the albedo lit by the sun (Lambert + sky + soft shadow) — computed once per film, the frames then only
   look it up (the sun does not move within a 15-second film) */
void bake(int W, int H, float dx, const float *h, const uint8_t *alb, const float *sun, uint8_t *lit) {
  Scene S = { W, H, dx, h, alb, 0, 0, 0, 0, 0 };
  const float maxx = (W - 1) * dx, maxy = (H - 1) * dx;
  #pragma omp parallel for schedule(dynamic, 8)
  for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) {
    float x = i * dx, y = j * dx, z = hget(&S, i, j);
    float nx = (hget(&S, i - 1, j) - hget(&S, i + 1, j)) / (2 * dx), ny = (hget(&S, i, j + 1) - hget(&S, i, j - 1)) / (2 * dx);
    float nn = sqrtf(nx * nx + ny * ny + 1.f); float N[3] = { nx / nn, ny / nn, 1.f / nn };
    float ndl = fmaxf(0.f, N[0] * sun[0] + N[1] * sun[1] + N[2] * sun[2]);
    float sh = 1.f;
    if (ndl > 0) {
      float st = 0.3f;
      for (int k = 0; k < 80 && st < 80.f; k++) {
        float qx = x + sun[0] * st, qy = y - sun[1] * st, qz = z + 0.01f + sun[2] * st;
        if (qx < 0 || qy < 0 || qx > maxx || qy > maxy) break;
        float a2 = qz - height(&S, qx, qy); if (a2 < 0) { sh = 0.f; break; }
        sh = fminf(sh, 6.f * a2 / st); st += fmaxf(0.2f, a2 * 0.4f);
      }
      sh = clampf(sh, 0, 1); sh = sh * sh * (3.f - 2.f * sh);
    }
    float amb = 0.42f + 0.18f * N[2];
    for (int k = 0; k < 3; k++) {
      float v = alb[((size_t)j * W + i) * 3 + k] / 255.f * (amb + 0.95f * ndl * (0.25f + 0.75f * sh));
      lit[((size_t)j * W + i) * 3 + k] = (uint8_t)(clampf(v, 0, 1) * 255.f + 0.5f);
    }
  }
}

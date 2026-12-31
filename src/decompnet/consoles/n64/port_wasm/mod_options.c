/* The options of the mods built into the game (docs/MODDING.md, "Options"): what a player chose, read while the game
 * runs, so a change needs no build and no restart.
 *
 * PORT_MOD_OPTIONS names what the mods declare (mods/options.py rows: one line each, parts apart by tabs), and
 * PORT_MOD_VALUES the file of the player's values that the Modding tab writes too (`mod/option=value` lines). The
 * mods' getters (recomp_get_config_u32 and its siblings, mods/native.py) ask for an option by its line's start and
 * give the default they were built with, which stands when there is no file or it holds a value the option doesn't
 * take. The file is read again at most four times a second, and only while something asks. */
#include <math.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "mod_options.h"

struct w2c_env; /* (wasm2c's names for the imports: game.h, which only the port's own build has) */
uint8_t *port_memory(void);

enum { OPT_BOOL, OPT_ENUM, OPT_NUMBER, OPT_STRING };
enum { PARTS = 13, MOST_CHOICES = 32, TEXT = 256 };

typedef struct {
    char *key, *mod_id, *mod, *id, *name, *about; /* `key`: "mod/option=", as the values file starts the line */
    int type, precision, percent, count;
    double min, max, step, fallback, value; /* a Bool's 0 or 1, an Enum's choice by number, a Number */
    char *choices[MOST_CHOICES];
    char fallback_text[TEXT], text[TEXT]; /* a String */
} Option;

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static Option *options;
static int count, started;
static time_t read_second;
static long read_quarter;

/* The value a text holds for this option; 0 when it isn't one the option takes (mods/options.py `accepts`). */
static int parse(const Option *o, const char *text, double *number) {
    char *end;
    if (o->type == OPT_STRING) return strlen(text) < TEXT;
    if (o->type == OPT_BOOL) { *number = !strcmp(text, "true"); return *number || !strcmp(text, "false"); }
    if (o->type == OPT_ENUM) {
        for (int c = 0; c < o->count; c++) if (!strcmp(o->choices[c], text)) { *number = c; return 1; }
        return 0;
    }
    double v = strtod(text, &end);
    if (end == text || *end || !isfinite(v)) return 0;
    if (v != o->fallback) {
        if (v < o->min || v > o->max) return 0;
        double steps = o->step > 0 ? (v - o->min) / o->step : 0;
        if (v != o->max && fabs(steps - floor(steps + 0.5)) >= 1e-6) return 0;
    }
    *number = v;
    return 1;
}

static void write_value(const Option *o, char *out, size_t size) { /* as the file has it */
    if (o->type == OPT_STRING) snprintf(out, size, "%s", o->text);
    else if (o->type == OPT_BOOL) snprintf(out, size, "%s", o->value ? "true" : "false");
    else if (o->type == OPT_ENUM) snprintf(out, size, "%s", o->count ? o->choices[(int)o->value] : "");
    else {
        snprintf(out, size, "%.15g", o->value); /* the short spelling where it is the same number */
        if (strtod(out, NULL) != o->value) snprintf(out, size, "%.17g", o->value);
    }
}

static void show_value(const Option *o, char *out, size_t size) { /* as a menu has it */
    if (o->type == OPT_BOOL) snprintf(out, size, "%s", o->value ? "On" : "Off");
    else if (o->type == OPT_NUMBER) snprintf(out, size, "%.*f%s", o->precision, o->value, o->percent ? "%" : "");
    else write_value(o, out, size);
}

/* A line of any length without its end; the caller frees it. NULL at the end of the file. */
static char *line_of(FILE *f) {
    size_t n = 0, room = 256;
    char *line = malloc(room);
    int c = 0;
    while (line && (c = fgetc(f)) != EOF && c != '\n') {
        if (n + 1 >= room) { char *more = realloc(line, room *= 2); if (!more) { free(line); return NULL; } line = more; }
        line[n++] = (char)c;
    }
    if (!line || (c == EOF && !n)) { free(line); return NULL; }
    while (n && line[n - 1] == '\r') n--;
    line[n] = 0;
    return line;
}

static void declare(char *line) { /* (kept: the options point into it) */
    char *part[PARTS + MOST_CHOICES];
    int n = 0;
    for (char *p = line; p && n < PARTS + MOST_CHOICES; n++) {
        part[n] = p;
        if ((p = strchr(p, '\t'))) *p++ = 0;
    }
    if (n < PARTS) { free(line); return; }
    Option *more = realloc(options, (size_t)(count + 1) * sizeof *options);
    if (!more) { free(line); return; }
    options = more;
    Option *o = &options[count++];
    memset(o, 0, sizeof *o);
    o->key = part[0]; o->mod_id = part[1]; o->mod = part[2]; o->id = part[3]; o->name = part[4];
    o->type = atoi(part[5]);
    o->min = strtod(part[7], NULL); o->max = strtod(part[8], NULL); o->step = strtod(part[9], NULL);
    o->precision = atoi(part[10]); o->percent = atoi(part[11]); o->about = part[12];
    for (int i = PARTS; i < n; i++) o->choices[o->count++] = part[i];
    if (o->type == OPT_STRING) snprintf(o->fallback_text, sizeof o->fallback_text, "%s", part[6]);
    else if (o->type == OPT_NUMBER) o->fallback = strtod(part[6], NULL);
    else if (!parse(o, part[6], &o->fallback)) o->fallback = 0;
}

static void back_to_defaults(Option *o) { o->value = o->fallback; memcpy(o->text, o->fallback_text, sizeof o->text); }

static const char *values_path(void) { const char *p = getenv("PORT_MOD_VALUES"); return p && *p ? p : NULL; }

static void read_values(void) {
    for (int i = 0; i < count; i++) back_to_defaults(&options[i]);
    FILE *f = values_path() ? fopen(values_path(), "r") : NULL;
    if (!f) return;
    for (char *line; (line = line_of(f)); free(line))
        for (int i = 0; i < count; i++) {
            size_t k = strlen(options[i].key);
            double v;
            if (strncmp(line, options[i].key, k)) continue;
            back_to_defaults(&options[i]); /* (the last line of two counts, as the tab reads them) */
            if (!parse(&options[i], line + k, &v)) break;
            if (options[i].type == OPT_STRING) snprintf(options[i].text, sizeof options[i].text, "%s", line + k);
            else options[i].value = v;
            break;
        }
    fclose(f);
}

/* With the lock held: the declarations, once, and the values as they are now. */
static void fresh(int now) {
    struct timespec t = {0, 0};
    if (!started) {
        const char *path = getenv("PORT_MOD_OPTIONS");
        FILE *f = path && *path ? fopen(path, "r") : NULL;
        started = now = 1;
        if (f) { for (char *line; (line = line_of(f));) declare(line); fclose(f); }
    }
    if (!count) return;
    clock_gettime(CLOCK_REALTIME, &t);
    if (!now && t.tv_sec == read_second && t.tv_nsec / 250000000 == read_quarter) return;
    read_second = t.tv_sec; read_quarter = t.tv_nsec / 250000000;
    read_values();
}

/* With the lock held: this option's line written (or taken out), every other line kept as it is: the file is the
   whole project's, with the values of mods that are off. */
static void keep(const Option *o, int remove_line) {
    const char *path = values_path();
    char tmp[4200], text[TEXT];
    if (!path || snprintf(tmp, sizeof tmp, "%s.tmp", path) >= (int)sizeof tmp) return;
    FILE *out = fopen(tmp, "w"), *in = fopen(path, "r");
    if (!out) { if (in) fclose(in); fprintf(stderr, "the mods' options couldn't be kept in %s\n", path); return; }
    if (in) {
        for (char *line; (line = line_of(in)); free(line))
            if (strncmp(line, o->key, strlen(o->key))) fprintf(out, "%s\n", line);
        fclose(in);
    }
    write_value(o, text, sizeof text);
    if (!remove_line) fprintf(out, "%s%s\n", o->key, text);
    int bad = ferror(out);
    if (fclose(out) || bad) { remove(tmp); fprintf(stderr, "the mods' options couldn't be kept in %s\n", path); return; }
#ifdef _WIN32
    remove(path); /* (rename doesn't replace there) */
#endif
    if (rename(tmp, path)) fprintf(stderr, "the mods' options couldn't be kept in %s\n", path);
}

/* ---------------------------------------------------------------- what the mods' getters ask */

static Option *find(const char *key) {
    for (int i = 0; i < count; i++) if (!strcmp(options[i].key, key)) return &options[i];
    return NULL;
}

double w2c_env_decomp_mod_option_number(struct w2c_env *e, uint32_t key, double fallback) {
    (void)e;
    pthread_mutex_lock(&lock);
    fresh(0);
    Option *o = find((const char *)port_memory() + key);
    if (o && o->type != OPT_STRING) fallback = o->value;
    pthread_mutex_unlock(&lock);
    return fallback;
}

/* The text of a String into the game's memory; 0 when the mod's own default stands. */
uint32_t w2c_env_decomp_mod_option_text(struct w2c_env *e, uint32_t key, uint32_t out, uint32_t size) {
    (void)e;
    pthread_mutex_lock(&lock);
    fresh(0);
    Option *o = find((const char *)port_memory() + key);
    int found = o && o->type == OPT_STRING && strlen(o->text) < size;
    if (found) memcpy(port_memory() + out, o->text, strlen(o->text) + 1);
    pthread_mutex_unlock(&lock);
    return (uint32_t)found;
}

/* ---------------------------------------------------------------- what the menus ask */

int port_mod_options(void) {
    pthread_mutex_lock(&lock);
    fresh(0);
    int n = count;
    pthread_mutex_unlock(&lock);
    return n;
}

int port_mod_option(int i, char *mod, size_t mod_size, char *name, size_t name_size, char *value, size_t value_size) {
    pthread_mutex_lock(&lock);
    fresh(0);
    int here = i >= 0 && i < count;
    if (here) {
        snprintf(mod, mod_size, "%s", options[i].mod);
        snprintf(name, name_size, "%s", options[i].name);
        show_value(&options[i], value, value_size);
    }
    pthread_mutex_unlock(&lock);
    return here;
}

void port_mod_option_step(int i, int direction) {
    pthread_mutex_lock(&lock);
    fresh(1);
    if (i >= 0 && i < count && options[i].type != OPT_STRING) {
        Option *o = &options[i];
        if (o->type == OPT_NUMBER) {
            double step = o->step > 0 ? o->step : pow(10, -o->precision);
            /* from the grid of steps, not the value (a tenth added ten times isn't one), and without its last digits */
            char text[32];
            snprintf(text, sizeof text, "%.12g", o->min + (floor((o->value - o->min) / step + 0.5) + direction) * step);
            double v = strtod(text, NULL);
            o->value = v < o->min ? o->min : v > o->max ? o->max : v;
        } else {
            int n = o->type == OPT_BOOL ? 2 : o->count;
            if (n) o->value = ((int)o->value + direction + n) % n;
        }
        keep(o, 0);
    }
    pthread_mutex_unlock(&lock);
}

int port_mod_option_choose(int i, const char *text) {
    double v = 0;
    pthread_mutex_lock(&lock);
    fresh(1);
    int ok = i >= 0 && i < count && !strpbrk(text, "\r\n\t") && parse(&options[i], text, &v);
    if (ok) {
        if (options[i].type == OPT_STRING) snprintf(options[i].text, sizeof options[i].text, "%s", text);
        else options[i].value = v;
        keep(&options[i], 0);
    }
    pthread_mutex_unlock(&lock);
    return ok;
}

void port_mod_option_reset(int i) {
    pthread_mutex_lock(&lock);
    fresh(1);
    if (i >= 0 && i < count) { back_to_defaults(&options[i]); keep(&options[i], 1); }
    pthread_mutex_unlock(&lock);
}

typedef struct { char *text; size_t used, room; } Json;
static void put(Json *j, const char *text, size_t n) {
    if (j->used + n + 1 > j->room) {
        size_t room = (j->used + n + 1) * 2;
        char *more = realloc(j->text, room);
        if (!more) return;
        j->text = more; j->room = room;
    }
    memcpy(j->text + j->used, text, n);
    j->text[j->used += n] = 0;
}
static void raw(Json *j, const char *text) { put(j, text, strlen(text)); }
static void quoted(Json *j, const char *text) {
    char u[8];
    raw(j, "\"");
    for (; *text; text++) {
        if (*text == '"' || *text == '\\') { put(j, "\\", 1); put(j, text, 1); }
        else if ((unsigned char)*text < 32) { snprintf(u, sizeof u, "\\u%04x", *text); raw(j, u); }
        else put(j, text, 1);
    }
    raw(j, "\"");
}

char *port_mod_options_json(size_t *size) {
    static const char *const types[] = {"Bool", "Enum", "Number", "String"};
    char text[TEXT];
    Json j = {0};
    pthread_mutex_lock(&lock);
    fresh(0);
    raw(&j, "[");
    for (int i = 0; i < count; i++) {
        Option *o = &options[i];
        raw(&j, i ? ",{\"mod\":" : "{\"mod\":"); quoted(&j, o->mod);
        raw(&j, ",\"name\":"); quoted(&j, o->name);
        raw(&j, ",\"about\":"); quoted(&j, o->about);
        raw(&j, ",\"type\":"); quoted(&j, types[o->type & 3]);
        write_value(o, text, sizeof text);
        raw(&j, ",\"value\":"); quoted(&j, text);
        snprintf(text, sizeof text, ",\"min\":%.17g,\"max\":%.17g,\"step\":%.17g,\"percent\":%d,\"choices\":[", o->min,
                 o->max, o->step, o->percent);
        raw(&j, text);
        for (int c = 0; c < o->count; c++) { if (c) raw(&j, ","); quoted(&j, o->choices[c]); }
        raw(&j, "]}");
    }
    raw(&j, "]");
    pthread_mutex_unlock(&lock);
    *size = j.used;
    return j.text;
}

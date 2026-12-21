#include "app/engine_module.h"
#include <string.h>
#include <stdio.h>
#include <dlfcn.h>

static const MiniEngineApiV4 *api;
static MiniEngine *engine;
static int inputs;
static void progress(MiniStats stats) {
    if (!inputs) inputs = api->base.status(engine).used_tokens - stats.tokens;
    if (stats.tokens == 1 || stats.tokens % 4 == 0) {
        printf("|%d %f %f %d\n",stats.tokens,stats.tokens_per_second,stats.first_seconds,inputs);
        fflush(stdout);
    }
}
static void discard(const char *s, size_t n, MiniStats stats, void *unused) { progress(stats); }

// Encode arbitrary multiline answers without colliding with the frame delimiters.
static void emit(const char *s, size_t n, MiniStats stats, void *unused) {
    progress(stats);
    static const char digits[] = "0123456789abcdef";
    for (size_t i = 0; i < n; ++i) {
        unsigned char byte = s[i];
        putchar(digits[byte >> 4]);
        putchar(digits[byte & 15]);
    }
}

int main(int argc, char **argv) {
    if (argc != 3) return 1;
    void *lib = dlopen(argv[1], RTLD_NOW);
    api = lib ? dlsym(lib, "mini_engine_api_v4") : NULL;
    if (!api) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    atomic_bool cancel = false;
    MiniOptions opts = {.model_path=argv[2], .context=4096, .max_tokens=384,
                        .seed=42, .quiet_backend=true};
    const char *error;
    engine = api->base.open(&opts, &cancel, &error);
    if (!engine) { fprintf(stderr, "%s\n", error); return 1; }
    puts("ready"); fflush(stdout);
    char prompt[4096];
    while (fgets(prompt, sizeof prompt, stdin)) {
        prompt[strcspn(prompt, "\n")] = 0;
        for (char *p = prompt; *p; ++p) if (*p == 31) *p = 10;
        inputs = 0;
        char mode = prompt[0];
        if (mode != 'P') api->base.reset(engine);
        // NULL grammar retains native sampling with a per-request token limit.
        const char *grammar = mode == 'Q' ? "root ::= [ ]? [A-D] [.]" : NULL;
        int limit = mode == 'Q' ? 4 : mode == 'P' ? 64 : mode == 'C' ? 384 : 160;
        MiniResult r = api->generate_grammar(engine, prompt + 1, grammar, limit, false,
                                             &cancel, mode == 'P' ? discard : emit, NULL);
        if (r.error) { fprintf(stderr, "%s\n", r.error); return 1; }
        printf("\t%d\t%.9f\t%.9f\t%d\n", r.stats.tokens, r.stats.tokens_per_second,
               r.stats.first_seconds, r.status == MINI_LIMIT);
        fflush(stdout);
    }
    api->base.close(engine);
    dlclose(lib);
}

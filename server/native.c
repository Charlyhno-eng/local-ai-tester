#include "app/engine_module.h"
#include <string.h>
#include <stdlib.h>
#include <limits.h>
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

// Only watch constrained code retries. A looping response stays incomplete.
typedef struct {
    atomic_bool *cancel;
    char tail[384];
    size_t used;
} LoopGuard;

static void observe(LoopGuard *guard, const char *s, size_t n) {
    const size_t width = sizeof guard->tail;
    if (n > width) {
        s += n - width;
        n = width;
    }
    if (guard->used + n > width) {
        memmove(guard->tail, guard->tail + guard->used + n - width, width - n);
        guard->used = width - n;
    }
    memcpy(guard->tail + guard->used, s, n);
    guard->used += n;
    if (guard->used < width) return;
    // At least twelve consecutive identical byte sequences.
    for (size_t period = 1; period <= width / 12; period++) {
        if (!memcmp(guard->tail, guard->tail + period, width - period)) {
            atomic_store(guard->cancel, true);
            return;
        }
    }
}

// Encode arbitrary multiline answers without colliding with the frame delimiters.
static void emit(const char *s, size_t n, MiniStats stats, void *data) {
    if (data) observe(data, s, n);
    progress(stats);
    static const char digits[] = "0123456789abcdef";
    for (size_t i = 0; i < n; ++i) {
        unsigned char byte = s[i];
        putchar(digits[byte >> 4]);
        putchar(digits[byte & 15]);
    }
}

int main(int argc, char **argv) {
    if (argc != 3 && argc != 4) return 1;
    void *lib = dlopen(argv[1], RTLD_NOW);
    api = lib ? dlsym(lib, "mini_engine_api_v4") : NULL;
    if (!api) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    atomic_bool cancel = false;
    MiniOptions opts = {.model_path=argv[2], .threads=argc == 4 ? atoi(argv[3]) : 0, .context=4096, .max_tokens=INT_MAX,
                        .seed=42, .quiet_backend=true};
    const char *error;
    engine = api->base.open(&opts, &cancel, &error);
    if (!engine) { fprintf(stderr, "%s\n", error); return 1; }
    puts("ready"); fflush(stdout);
    char *prompt = NULL;
    size_t size = 0;
    while (getline(&prompt, &size, stdin) >= 0) {
        prompt[strcspn(prompt, "\n")] = 0;
        for (char *p = prompt; *p; ++p) if (*p == 31) *p = 10;
        inputs = 0;
        char mode = prompt[0];
        api->base.reset(engine);
        // Lowercase modes belong to the full benchmark. Bound each answer
        // so a looping completion cannot trigger unlimited prompt replays.
        bool full = mode == 'q' || mode == 'c' || mode == 'r';
        const char *grammar = (mode == 'Q' || mode == 'q') ? "root ::= [ ]? [A-D] [.]" : NULL;
        // A single code block, without trailing commentary. No solution
        // logic or reference values enter the grammar.
        if (mode == 'x')
            grammar = "root ::= \"```c\\n\" include* \"int solve(\" [^()\\n]+ \")\" [ \\t\\n]* block [ \\t\\n]* \"```\"\n"
                      "include ::= \"#include\" [ ]* \"<\" (\"assert.h\" | \"complex.h\" | \"ctype.h\" | \"errno.h\" |"
                      " \"fenv.h\" | \"float.h\" | \"inttypes.h\" | \"iso646.h\" |"
                      " \"limits.h\" | \"locale.h\" | \"math.h\" | \"setjmp.h\" |"
                      " \"signal.h\" | \"stdalign.h\" | \"stdarg.h\" | \"stdatomic.h\" |"
                      " \"stdbool.h\" | \"stddef.h\" | \"stdint.h\" | \"stdio.h\" |"
                      " \"stdlib.h\" | \"stdnoreturn.h\" | \"string.h\" | \"tgmath.h\" |"
                      " \"threads.h\" | \"time.h\" | \"uchar.h\" | \"wchar.h\" |"
                      " \"wctype.h\") \">\" [ \\t\\n]+\n"
                      "block ::= \"{\" ([^`{}/] | \"/\" [^/*`{}] | block)* \"}\"";
        if (mode == 'y')
            grammar = "root ::= \"```python\\ndef solve(x):\" [^`#]* \"```\"";
        full = full || mode == 'x' || mode == 'y';
        char *question = prompt + 1;
        int limit = mode == 'P' ? 64 : 0;
        if (full) {
            char *end;
            long budget = strtol(question, &end, 10);
            if (*end != ':' || budget < 1 || budget > 3072) return 1;
            limit = (int)budget;
            question = end + 1;
        }
        atomic_store(&cancel, false);
        LoopGuard guard = {.cancel = &cancel};
        MiniResult r = api->generate_grammar(engine, question, grammar, limit, false,
                                             &cancel, mode == 'P' ? discard : emit,
                                             (mode == 'x' || mode == 'y') ? &guard : NULL);
        // V4 cannot resize a running context. Replay only this prompt from scratch.
        if ((r.error && !strcmp(r.error, "The question is too long for this context.")) ||
            (!r.error && r.status == MINI_LIMIT && !limit)) {
            if (opts.context > INT_MAX / 2) return 1;
            int previous = api->base.status(engine).context;
            opts.context *= 2;
            printf("!%d\n", opts.context);
            fflush(stdout);
            api->base.close(engine);
            engine = api->base.open(&opts, &cancel, &error);
            if (!engine) { fprintf(stderr, "%s\n", error); return 1; }
            if (api->base.status(engine).context <= previous) {
                fputs("Engine could not expand its context.\n", stderr);
                api->base.close(engine);
                return 1;
            }
            continue;
        }
        if (r.error) { fprintf(stderr, "%s\n", r.error); return 1; }
        printf("\t%d\t%.9f\t%.9f\t%d\n", r.stats.tokens, r.stats.tokens_per_second,
               r.stats.first_seconds, r.status == MINI_LIMIT || atomic_load(&cancel));
        fflush(stdout);
    }
    api->base.close(engine);
    free(prompt);
    dlclose(lib);
}
